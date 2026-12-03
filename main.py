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


if __name__ == "__main__":
    run_state = start_run()
    email_result = {"emails_found": 0, "emails": [], "processed_uids": []}
    generated_artifacts = {}
    stage = "fetch"
    try:
        # 1. Processa novos e-mails e gera arquivos nas pastas
        email_result = process_emails(commit=False, return_details=True)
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
        if failed_messages or acknowledgement["failed"]:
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
