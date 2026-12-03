"""Bounded catalog comparison for collection and rebuild diagnostics."""
import json
from pathlib import Path

from audit_catalog_coverage import audit_catalog, catalog_slugs
from report_definitions import REPORT_DEFINITIONS


def capture_catalog(path):
    """Distinguish missing and malformed baselines without exposing contents."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        catalog_slugs(payload)
    except FileNotFoundError:
        return "missing", None
    except (OSError, ValueError, TypeError):
        return "invalid", None
    return "valid", payload


def observe_catalog_change(before, after, definitions=REPORT_DEFINITIONS):
    before_status, previous = before
    after_status, current = after
    if after_status != "valid":
        return {
            "scope": "catalog_coverage",
            "status": "not_verified",
            "baseline_status": before_status,
            "current_status": after_status,
        }
    result = audit_catalog(current, definitions, previous if before_status == "valid" else None)
    result["status"] = "observed"
    result["baseline_status"] = before_status
    result["current_status"] = after_status
    return result


def emit_catalog_change(before, path):
    """Log a diagnostic after structural validation, not a publication receipt."""
    result = observe_catalog_change(before, capture_catalog(path))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return result
