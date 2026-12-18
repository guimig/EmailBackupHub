import json
import sys

from catalog_observation import capture_catalog, emit_catalog_change
from data_generator import DATA_DIR, cleanup_retention_candidates, generate_data_files
from email_processor import process_emails
from git_utils import RETRY_EXIT_CODE, RemoteMainAdvanced, commit_changes, ensure_current_main
from html_generator import create_latest_summary_html, update_root_index
from imap_client import mark_emails_as_seen
from ingestion_observation import build_ingestion_observation
from report_definitions import REPORT_DEFINITIONS
from run_logger import add_run_error, finish_run, start_run, write_run_log_safely
from validate_data import validate_repository



def special_folders(mail):
    """Resolve Gmail special-use flags without guessing localized names."""
    import re
    status, lines = mail.list()
    folders = {}
    if status == "OK":
        for line in lines or []:
            if not isinstance(line, bytes):
                continue
            match = re.fullmatch(rb'\(([^)]*)\) "[^"]*" ("[^"\r\n]+"|[^\s"]+)', line)
            if match:
                flags = match[1].lower().split()
                for key in ("all", "junk", "trash"):
                    if b"\\" + key.encode() in flags:
                        folders[key] = match[2]
    return folders


def recover_recent_seen(result, archive=None):
    """Backfill missing daily files only. Never enqueue seen UIDs for STORE."""
    from datetime import datetime, timedelta
    from email import policy, message_from_bytes
    from email.utils import parsedate_to_datetime, parseaddr
    from pathlib import Path
    from config import BACKUP_FOLDER, TIMEZONE, EMAIL_SENDER, EMAIL_ADDRESS
    from email_processor import normalize_title, process_message
    from imap_client import connect_imap, mailbox_uidvalidity, extract_verified_body

    today = datetime.now(TIMEZONE).date()
    start = today - timedelta(days=3)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    since = f"{start.day:02}-{months[start.month-1]}-{start.year}"
    sender = "naoresponda@serpro.gov.br"

    counts = dict(matched=0, handled=0, sender_mismatch=0, unknown_report=0,
                  outside_window=0, existing=0, missing=0, failures=0)

    def target(msg):
        if parseaddr(str(msg.get("From", "")))[1].lower() != sender:
            counts["sender_mismatch"] += 1
            return None
        slug = normalize_title(msg.get("Subject", ""))
        if slug not in REPORT_DEFINITIONS or not msg.get("Date"):
            counts["unknown_report"] += 1
            return None
        day = parsedate_to_datetime(msg["Date"]).date()
        if start <= day <= today:
            return Path(BACKUP_FOLDER) / slug / f"{slug}_{day:%d-%m-%Y}.html"
        counts["outside_window"] += 1
        return None

    mail = connect_imap()
    try:
        if mail.select(archive or "inbox", readonly=True)[0] != "OK":
            raise RuntimeError("INBOX indisponivel")
        identity = mailbox_uidvalidity(mail)
        if not archive and result.get("mailbox_uidvalidity") not in (None, identity):
            raise RuntimeError("UIDVALIDITY mudou")
        # Same domain as the ordinary query. Verify the full address on both
        # header and body. Ignore flag changes between the two IMAP sessions.
        status, rows = mail.uid("search", None, f'(SINCE {since} FROM "{EMAIL_SENDER}")')
        if status != "OK" or not rows or not isinstance(rows[0], bytes):
            raise RuntimeError("Busca de lidos indisponivel")
        candidates = set(rows[0].split())
        counts["imap_matches"] = len(candidates)
        counts["gmail_extra"] = 0
        counts["by_date"] = {}
        counts["to_login"] = 0
        gmail = b"X-GM-EXT-1" in mail.capabilities or "X-GM-EXT-1" in mail.capabilities
        if gmail and not archive:
            # Use a Unix timestamp to avoid Gmail's Pacific date boundary.
            midnight = TIMEZONE.localize(datetime.combine(start, datetime.min.time()))
            query = f'"in:inbox from:{sender} after:{int(midnight.timestamp()) - 1}"'
            try:
                code, hits = mail.uid("search", None, "X-GM-RAW", query)
                if code != "OK" or not hits or not isinstance(hits[0], bytes):
                    raise RuntimeError("Busca complementar indisponivel")
                extra = set(hits[0].split()) - candidates
                counts["gmail_extra"] = len(extra)
                candidates.update(extra)
            except Exception as exc:
                print("::warning::Busca complementar Gmail indisponivel: " + type(exc).__name__)
                counts["gmail_extra"] = None
        counts["matched"] = len(candidates)
        failures = 0
        handled = set() if archive else {str(item.get("uid")) for item in result["emails"]}
        # Prefer the latest delivery when multiple copies exist for the day.
        for uid in sorted(candidates, key=int, reverse=True):
            if uid.decode("ascii") in handled:
                counts["handled"] += 1
                continue
            try:
                status, parts = mail.uid("fetch", uid, "(UID BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE TO X-FORWARDED-TO X-FORWARDED-FOR)])")
                headers = [part[1] for part in parts or [] if isinstance(part, tuple)]
                if status != "OK" or len(headers) != 1:
                    raise RuntimeError("Cabecalho indisponivel")
                header = message_from_bytes(headers[0], policy=policy.default)
                path = target(header)
                if path is None:
                    continue
                date_key = parsedate_to_datetime(header["Date"]).date().isoformat()
                counts["by_date"][date_key] = counts["by_date"].get(date_key, 0) + 1
                if EMAIL_ADDRESS and parseaddr(str(header.get("To", "")))[1].casefold() == EMAIL_ADDRESS.casefold():
                    counts["to_login"] += 1
                if header.get("X-Forwarded-To") or header.get("X-Forwarded-For"):
                    counts["forwarded"] = counts.get("forwarded", 0) + 1
                if path.exists():
                    counts["existing"] += 1
                    continue
                counts["missing"] += 1
                status, parts = mail.uid("fetch", uid, "(UID BODY.PEEK[])")
                raw = extract_verified_body(parts, uid) if status == "OK" else None
                if not raw:
                    raise RuntimeError("Corpo sem UID confirmado")
                msg = message_from_bytes(raw, policy=policy.default)
                if target(msg) != path:
                    raise RuntimeError("Cabecalho divergente")
                detail = process_message(msg, None if archive else uid.decode("ascii"), return_detail=True)
                result["emails"].append(detail)
                result["emails_found"] += 1
            except Exception as exc:
                failures += 1
                print("Falha individual na recuperacao: " + type(exc).__name__)
        counts["failures"] = failures
        print(json.dumps({"scope": "archive_scan" if archive else "recent_report_scan", "since": since, **counts}))
        if failures:
            raise RuntimeError("Recuperacao parcial")
        if gmail and not archive and not handled and today.isoformat() not in counts["by_date"]:
            folders = special_folders(mail)
            # Only aggregate counts for excluded folders. Never fetch their contents.
            for flag in ("junk", "trash"):
                if flag not in folders or mail.select(folders[flag], readonly=True)[0] != "OK":
                    continue
                code, hits = mail.uid("search", None, f'(SINCE {since} FROM "{sender}")')
                if code == "OK" and hits and isinstance(hits[0], bytes):
                    print(json.dumps({"scope": "excluded_folder", "folder": flag,
                                      "matches": len(hits[0].split())}))
            if "all" in folders:
                recover_recent_seen(result, archive=folders["all"])
            else:
                print("::warning::Pasta All Mail indisponivel")
    finally:
        mail.logout()


if __name__ == "__main__":
    run_state = start_run()
    email_result = {"emails_found": 0, "emails": [], "processed_uids": []}
    generated_artifacts = {}
    stage = "fetch"
    try:
        # 1. Processa novos e-mails e gera arquivos nas pastas
        email_result = process_emails(commit=False, return_details=True)
        recovery_failed = False
        try:
            recover_recent_seen(email_result)
        except Exception as exc:
            # Preserve ordinary publication, but make a degraded run visible.
            recovery_failed = True
            print("::warning::Falha na recuperacao de lidos: " + type(exc).__name__)
        processed_uids = email_result["processed_uids"]
        print(json.dumps(build_ingestion_observation(email_result["emails"], REPORT_DEFINITIONS), ensure_ascii=False))
        stage = "generation"
        index_path = DATA_DIR / "index.json"
        previous_catalog = capture_catalog(index_path)
        cleanup_summary = cleanup_retention_candidates()

        # 2. Cria arquivos .html na raiz com os ultimos relatorios de cada pasta
        create_latest_summary_html()

        # 3. Atualiza o index.html com todos os links
        update_root_index()

        # 4. Atualiza a API estatica e os dados para paginas complementares
        generated_artifacts = generate_data_files() or {}
        generated_artifacts["retention_cleanup"] = cleanup_summary
        stage = "validation"
        validation = validate_repository(strict=True)
        generated_artifacts["validation"] = {
            "errors_count": len(validation.errors),
            "warnings_count": len(validation.warnings),
            "checked_json": validation.checked_json,
        }
        if validation.errors:
            raise RuntimeError("Validacao estatica falhou; erros: " + str(len(validation.errors)))
        emit_catalog_change(previous_catalog, index_path)

        # 5. Rotinas horarias sem mudancas de conteudo nao devem versionar
        # logs nem gerar commits; o workflow Actions conserva o registro da execucao.
        from git_utils import has_generated_changes
        stage = "publication"
        changed = has_generated_changes()
        generated_artifacts["acknowledgement"] = {"status": "not_yet_confirmed", "requested": len(processed_uids)}
        if changed or any(item.get("status") == "failed" for item in email_result["emails"]):
            write_run_log_safely(finish_run(run_state, email_result, generated_artifacts))

        # 6. Publica apenas alteracoes reais e entao marca os e-mails como lidos.
        if changed:
            commit_changes()
        else:
            ensure_current_main()
            print("Nenhuma alteracao nos artefatos; commit e log publico dispensados.")
        stage = "acknowledgement"
        acknowledgement = mark_emails_as_seen(processed_uids, email_result.get("mailbox_uidvalidity"))
        failed_messages = sum(item.get("status") == "failed" for item in email_result["emails"])
        print(json.dumps({
            "scope": "collection_result",
            "emails_found": email_result["emails_found"],
            "emails_processed": sum(item.get("status") == "processed" for item in email_result["emails"]),
            "emails_skipped": sum(item.get("status") == "skipped" for item in email_result["emails"]),
            "emails_failed": failed_messages,
            "data_changed": changed,
            "acknowledgement": acknowledgement,
        }, ensure_ascii=False))
        # Published data remains valid even if acknowledgement fails. A STORE
        # followed by a failed verification may already have marked a message read.
        if recovery_failed or failed_messages or acknowledgement["failed"]:
            sys.exit(1)

    except RemoteMainAdvanced:
        # A local generation conflict never acknowledges an e-mail or publishes
        # an error record built against the superseded revision.
        print("main avancou; a coleta deve ser repetida a partir da nova revisao.")
        sys.exit(RETRY_EXIT_CODE)
    except Exception as e:
        add_run_error(run_state, stage, e)
        write_run_log_safely(finish_run(run_state, email_result, generated_artifacts, status="error"))
        print("Falha no processo principal: etapa=" + stage + "; tipo=" + type(e).__name__)
        sys.exit(1)
