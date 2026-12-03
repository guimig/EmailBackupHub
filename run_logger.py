import datetime
import json
import re
import time
from pathlib import Path
from privacy_redaction import redact_public_value
from report_storage import STORAGE_OUTCOMES

from config import (
    LOG_MAX_EMAIL_ENTRIES,
    LOG_MAX_LIST_ITEMS,
    REPO_ROOT,
    TIMEZONE,
)


RUN_LOG_PATH = Path(REPO_ROOT) / "data" / "run-log.json"
RUN_LOG_SCHEMA_VERSION = "1.0"
MAX_RECENT_RUNS = 20


def mask_text(value, keep=0):
    if value in (None, ""):
        return None
    text = str(value)
    if keep <= 0:
        return "[mascarado]"
    return f"{text[:keep]}..." if len(text) > keep else text


PUBLIC_REASONS = {
    "nao_houve_retorno", "fetch_or_decode_failed", "report_storage_failed",
    "subject_identifier_requires_review", "body_identifier_requires_review",
    "falha_detalhe_restrito",
}
PUBLIC_STAGES = {"main", "fetch", "generation", "validation", "publication", "acknowledgement"}


def safe_reason(value):
    if value in (None, ""):
        return None
    return value if isinstance(value, str) and value in PUBLIC_REASONS else "falha_detalhe_restrito"


def safe_error_entry(item):
    if not isinstance(item, dict):
        return {"stage": "main", "message": "Error"}
    stage = item.get("stage")
    message = item.get("message")
    # Exception classes are useful for diagnostics; arbitrary exception text
    # can contain mailbox identities, paths, report text or credentials.
    if not isinstance(message, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}", message):
        message = "Error"
    return {"stage": stage if stage in PUBLIC_STAGES else "main", "message": message}


def safe_email_entry(item):
    if not isinstance(item, dict):
        return {}
    if "truncated" in item:
        return {"truncated": int(item["truncated"])}
    entry = {
        "slug": item.get("slug"),
        "status": item.get("status"),
        "reason": safe_reason(item.get("reason")),
        "html_path": item.get("html_path"),
        "email_date": item.get("email_date"),
        # The repository is public. Legacy config flags cannot opt out.
        "uid": "[omitido]" if item.get("uid") else None,
        "subject": mask_text(item.get("subject")),
        "sender": mask_text(item.get("sender")),
    }
    if item.get("status") == "processed" and item.get("storage_outcome") in STORAGE_OUTCOMES:
        entry["storage_outcome"] = item["storage_outcome"]
    return redact_public_value({key: value for key, value in entry.items() if value not in (None, "", [])})

def trim_list(value, limit=LOG_MAX_LIST_ITEMS):
    if not isinstance(value, list):
        return value
    result = value[:limit]
    if len(value) > limit:
        result.append({"truncated": len(value) - limit})
    return result


def compact_generated_artifacts(artifacts):
    result = {}
    for key, value in dict(artifacts or {}).items():
        if key in {"json_files", "html_reports"}:
            result[key] = trim_list(value)
        elif key in {"retention", "retention_cleanup"}:
            compact = dict(value or {})
            for sample_key in ("deleted_sample", "protected_sample"):
                if sample_key in compact:
                    compact[sample_key] = trim_list(compact[sample_key])
            errors = compact.pop("errors", None)
            if isinstance(errors, list):
                compact["errors_count"] = max(int(compact.get("errors_count") or 0), len(errors))
            result[key] = compact
        elif key == "validation":
            result[key] = {name: value[name] for name in ("errors_count", "warnings_count", "checked_json")
                           if isinstance(value, dict) and name in value}
            result[key]["details_omitted"] = True
        else:
            result[key] = value
    return redact_public_value(result)


def sanitize_run_record(run):
    if not isinstance(run, dict):
        return run
    result = dict(run)
    result["emails"] = [safe_email_entry(item) for item in (run.get("emails") or [])[:LOG_MAX_EMAIL_ENTRIES]]
    if len(run.get("emails") or []) > LOG_MAX_EMAIL_ENTRIES:
        result["emails"].append({"truncated": len(run.get("emails") or []) - LOG_MAX_EMAIL_ENTRIES})
    result["generated_artifacts"] = compact_generated_artifacts(run.get("generated_artifacts") or {})
    result["errors"] = [safe_error_entry(item) for item in (run.get("errors") or [])[:LOG_MAX_LIST_ITEMS]]
    return redact_public_value(result)


def start_run():
    return {
        "started_at": datetime.datetime.now(TIMEZONE),
        "started_monotonic": time.monotonic(),
        "errors": [],
    }


def add_run_error(run_state, stage, error):
    run_state.setdefault("errors", []).append(
        {
            "stage": stage if stage in PUBLIC_STAGES else "main",
            "message": type(error).__name__,
        }
    )


def finish_run(run_state, email_result=None, generated_artifacts=None, status=None):
    finished_at = datetime.datetime.now(TIMEZONE)
    started_at = run_state.get("started_at", finished_at)
    email_result = email_result or {}
    emails = email_result.get("emails", [])
    errors = [safe_error_entry(item) for item in run_state.get("errors", [])]
    failed_emails = [item for item in emails if item.get("status") == "failed"]
    skipped_no_return = [
        item
        for item in emails
        if item.get("status") == "skipped" and item.get("reason") == "nao_houve_retorno"
    ]
    safe_emails = [safe_email_entry(item) for item in emails[:LOG_MAX_EMAIL_ENTRIES]]
    if len(emails) > LOG_MAX_EMAIL_ENTRIES:
        safe_emails.append({"truncated": len(emails) - LOG_MAX_EMAIL_ENTRIES})
    html_reports = [
        item.get("html_path")
        for item in emails
        if item.get("status") == "processed" and item.get("html_path")
    ]
    updated_reports = sorted(
        {
            item.get("slug")
            for item in emails
            if item.get("status") == "processed" and item.get("slug")
        }
    )

    if status is None:
        status = "success"
        if errors or failed_emails:
            status = "partial" if updated_reports else "error"

    duration_seconds = max(0, round(time.monotonic() - run_state.get("started_monotonic", time.monotonic()), 3))
    artifact_summary = compact_generated_artifacts(generated_artifacts or {})
    artifact_summary.setdefault("html_reports", trim_list(html_reports))

    return {
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "duration_seconds": duration_seconds,
        "status": status,
        "emails_found": int(email_result.get("emails_found", len(emails))),
        "emails_processed": sum(1 for item in emails if item.get("status") == "processed"),
        "emails_skipped": sum(1 for item in emails if item.get("status") == "skipped"),
        "emails_skipped_no_return": len(skipped_no_return),
        "errors_count": len(errors) + len(failed_emails),
        "updated_reports": updated_reports,
        "emails": safe_emails,
        "generated_artifacts": artifact_summary,
        "errors": errors,
    }


def write_run_log(last_run):
    RUN_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    last_run = sanitize_run_record(last_run)
    previous = {}
    if RUN_LOG_PATH.exists():
        try:
            previous = json.loads(RUN_LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            previous = {}

    recent_runs = [last_run]
    previous_last = previous.get("last_run")
    if previous_last:
        recent_runs.append(sanitize_run_record(previous_last))
    previous_recent = previous.get("recent_runs", [])
    if not isinstance(previous_recent, list):
        previous_recent = []
    recent_runs.extend(sanitize_run_record(item) for item in previous_recent)

    deduplicated = []
    seen_started_at = set()
    for item in recent_runs:
        if not isinstance(item, dict):
            continue
        started_at = item.get("started_at")
        if started_at in seen_started_at:
            continue
        seen_started_at.add(started_at)
        deduplicated.append(item)

    payload = {
        "schema_version": RUN_LOG_SCHEMA_VERSION,
        "last_run": last_run,
        "recent_runs": deduplicated[:MAX_RECENT_RUNS],
    }
    RUN_LOG_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def write_run_log_safely(last_run):
    try:
        return write_run_log(last_run)
    except Exception as error:
        print("Falha ao registrar log de execucao: " + type(error).__name__)
        return None
