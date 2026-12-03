"""Bounded, privacy-minimized observations of completed message ingestion."""

from report_storage import STORAGE_OUTCOMES

OUTCOMES = ("processed", "no_return", "skipped_other", "failed", "unclassified")


def empty_counts():
    return dict.fromkeys(OUTCOMES, 0)


def classify(detail):
    if not isinstance(detail, dict):
        return "unclassified"
    status = detail.get("status")
    if status == "processed":
        return "processed"
    if status == "failed":
        return "failed"
    if status == "skipped":
        return "no_return" if detail.get("reason") == "nao_houve_retorno" else "skipped_other"
    return "unclassified"


def build_ingestion_observation(details, known_slugs):
    """Count observations, not publications or IMAP acknowledgements.

    Only exact keys in the configured report definitions may be emitted.
    All other message-derived values are discarded, including unknown slugs.
    """
    totals = empty_counts()
    unknown_report = empty_counts()
    reports = {}
    storage_counts = dict.fromkeys((*STORAGE_OUTCOMES, "unclassified"), 0)
    for detail in details:
        outcome = classify(detail)
        totals[outcome] += 1
        if outcome == "processed":
            storage = detail.get("storage_outcome")
            key = storage if storage in STORAGE_OUTCOMES else "unclassified"
            storage_counts[key] += 1
        slug = detail.get("slug") if isinstance(detail, dict) else None
        if isinstance(slug, str) and slug in known_slugs:
            reports.setdefault(slug, empty_counts())[outcome] += 1
        else:
            unknown_report[outcome] += 1
    return {
        "scope": "ingestion_observation",
        "schema_version": 1,
        "counts": totals,
        "storage_counts": storage_counts,
        "reports": dict(sorted(reports.items())),
        "unknown_report": unknown_report,
    }
