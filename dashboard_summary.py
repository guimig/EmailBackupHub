"""Compact read-only dashboard payload from existing report JSONs.

Raw report rows and audited metric provenance are preserved in the source JSONs.
This is an additive, optional summary for the GitHub Pages dashboard.
"""

from __future__ import annotations

from typing import Any

SUMMARY_VERSION = "1"


def compact_series(series_document: dict[str, Any] | None) -> dict[str, Any]:
    items = (series_document or {}).get("series") or []
    allowed = ("date", "date_iso", "hash_conteudo", "metrics", "metrics_meta", "metrics_quality", "exercicio", "exercise_reference")
    return {
        "series": [
            {key: item[key] for key in allowed if key in item}
            for item in items if isinstance(item, dict)
        ],
    }


def compact_report(document: dict[str, Any], series_document: dict[str, Any] | None) -> dict[str, Any]:
    """Keep columns, audited totals and series, but omit thousands of detail rows."""
    allowed = (
        "slug", "title", "date", "date_iso", "quality", "columns",
        "totals", "metrics", "metrics_meta", "column_schema",
    )
    compact = {key: document[key] for key in allowed if key in document}
    metadata = document.get("metadata") or {}
    compact["metadata"] = {"hash_conteudo": metadata.get("hash_conteudo")}
    for key in ("exercicio", "exercise_reference"):
        if key in metadata:
            compact["metadata"][key] = metadata[key]
    compact["row_types"] = [
        item for item in (document.get("row_types") or [])
        if isinstance(item, dict) and item.get("type") == "total"
    ]
    compact["series_data"] = compact_series(series_document)
    return compact


def build_dashboard_summary(
    generated_at: str,
    report_documents: dict[str, dict[str, Any]],
    series_documents: dict[str, dict[str, Any]],
    schema_version: str,
) -> dict[str, Any]:
    return {
        "schema_version": schema_version,
        "summary_version": SUMMARY_VERSION,
        "generated_at": generated_at,
        "reports": {
            slug: compact_report(document, series_documents.get(slug))
            for slug, document in sorted(report_documents.items())
        },
    }

# Only the financial panel consumes this projection. The full summary and
# consolidated historical series retain their original contracts.
CORE_VERSION = "1"
CORE_SLUGS = (
    "saldo-de-empenhos-a-liquidar-mes-a-mes",
    "saldos-de-empenhos-do-exercicio-conta-contabil",
    "despesas-empenhadas-liquidadas-e-pagas-mes-lancamento",
    "restos-a-pagar-rap",
    "recolhimento-proprio-gru",
    "credito-disponivel-mes-lancamento",
    "provisionamentos",
)


def build_dashboard_core(index, summary):
    if (not isinstance(index, dict) or not isinstance(summary, dict)
            or summary.get("summary_version") != SUMMARY_VERSION
            or not index.get("generated_at") or summary.get("generated_at") != index["generated_at"]
            or not index.get("schema_version") or summary.get("schema_version") != index["schema_version"]
            or not isinstance(index.get("reports"), list) or not isinstance(summary.get("reports"), dict)):
        raise ValueError("invalid_core_baseline")
    entries = {}
    for item in index["reports"]:
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str) or item["slug"] in entries:
            raise ValueError("invalid_core_catalog")
        entries[item["slug"]] = item
    if set(entries) != set(summary["reports"]):
        raise ValueError("core_baseline_coverage_mismatch")
    result = {}
    for slug in CORE_SLUGS:
        if slug not in entries:
            continue  # An actually absent report remains absent, never zero.
        item, doc = entries[slug], summary["reports"][slug]
        date = item.get("date_iso")
        digest = (item.get("metadata") or {}).get("hash_conteudo")
        if (not isinstance(date, str) or not date or not isinstance(digest, str) or not digest
                or not isinstance(doc, dict) or doc.get("slug") != slug or doc.get("date_iso") != date
                or (doc.get("metadata") or {}).get("hash_conteudo") != digest
                or "rows" in doc):
            raise ValueError("core_report_identity_mismatch")
        series = doc.get("series_data")
        if (not isinstance(series, dict) or not isinstance(series.get("series"), list)
                or any(not isinstance(point, dict) for point in series["series"])):
            raise ValueError("invalid_core_series")
        # latestSeriesMetric only accepts the exact current date and hash.
        # rapMetricIssue also scans earlier RAP metadata: retain RAP verbatim.
        points = series["series"] if slug == "restos-a-pagar-rap" else [
            point for point in series["series"]
            if point.get("date_iso") == date and point.get("hash_conteudo") == digest
        ]
        result[slug] = {**doc, "series_data": {**series, "series": points}}
    return {"schema_version": index["schema_version"], "summary_version": SUMMARY_VERSION,
            "core_version": CORE_VERSION, "generated_at": index["generated_at"], "reports": result}
