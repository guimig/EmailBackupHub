"""Read-only source-date and title-evidence diagnostics for current reports."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup

from audit_exercise_series import scope
from exercise_context import YEAR, exercise_reference
from publication_candidate import catalog, checked_path, read_json, source_hashes
from report_definitions import REPORT_DEFINITIONS

HEADER_BYTES = 256 * 1024
RAW_LABEL = re.compile(r"Relat[óo]rio gerado em:\s*(\d{2}/\d{2}/\d{4})", re.I)
HEADER_LABEL = re.compile(r"Relat[óo]rio\s+gerado\s+em\s*:\s*(\d{2}/\d{2}/\d{4})", re.I)


def date_signal(matches, published_date):
    valid, invalid = set(), 0
    for value in matches:
        try:
            valid.add(dt.datetime.strptime(value, "%d/%m/%Y").date())
        except ValueError:
            invalid += 1
    if invalid:
        state = "invalid_candidate"
    elif len(valid) > 1:
        state = "multiple_candidates"
    elif valid:
        state = "matches_published_date" if published_date in valid else "differs_from_published_date"
    else:
        state = "not_found"
    return {"status": state, "distinct_valid_dates": len(valid), "invalid_matches": invalid,
            "label_matches": len(matches)}


def title_years(title):
    return sorted({int(year) for year in YEAR.findall(title or "")})


def analyze(raw, published, columns):
    text = raw.decode("utf-8", errors="strict")
    date = dt.date.fromisoformat(published["date_iso"])
    # Raw regex matches the production extractor; additionally inspect visible
    # text in a bounded prefix, to detect markup or entities between the label
    # and date. Neither signal proves the accounting position or generation.
    raw_matches = RAW_LABEL.findall(text)
    prefix = raw[:HEADER_BYTES].decode("utf-8", errors="ignore")
    soup = BeautifulSoup(prefix, "html.parser")
    for node in soup(["script", "style"]):
        node.decompose()
    visible_matches = HEADER_LABEL.findall(soup.get_text(" ", strip=True))
    cell = soup.find("td", attrs={"colspan": "1"})
    title = cell.get_text(" ", strip=True) if cell else ""
    if not title and soup.title:
        title = soup.title.get_text(" ", strip=True)
    # Intentionally do not infer the original title from the filename or use
    # the configured display title as if it came directly from the source.
    source_years = title_years(title)
    display_years = title_years(published.get("title"))
    alternative = exercise_reference(title, date, columns)
    reference = published["metadata"]["exercise_reference"]
    published_scope = scope(reference, date)
    without_display_title = scope(alternative, date)
    return {"raw_label": date_signal(raw_matches, date),
            "visible_prefix_label": date_signal(visible_matches, date),
            "prefix_truncated": len(raw) > HEADER_BYTES,
            "source_title_found": bool(title),
            "source_title_years": source_years,
            "display_title_years": display_years,
            "title_years_differ": source_years != display_years,
            "published_exercise_scope": published_scope,
            "scope_using_source_title_and_published_columns": without_display_title,
            "scope_differs_without_display_title": published_scope != without_display_title}


def audit(root):
    root = Path(root).resolve()
    index = catalog(root)
    summary = read_json(root, "data/dashboard-summary.json")
    reports = summary.get("reports")
    if (summary.get("generated_at") != index["generated_at"] or not isinstance(reports, dict)
            or set(reports) != {r["slug"] for r in index["reports"]}):
        raise ValueError("summary_mismatch")
    rows, errors, counts = [], Counter(), Counter()
    for number, item in enumerate(index["reports"], 1):
        slug = item["slug"]
        identity = {"entry": number}
        if slug in REPORT_DEFINITIONS:
            identity["slug"] = slug
        try:
            raw = checked_path(root, item["html_path"]).read_bytes()
            digest = item["metadata"]["hash_conteudo"]
            if digest not in source_hashes(raw):
                errors["source_hash_mismatch"] += 1
                rows.append({**identity, "error": "source_hash_mismatch"})
                continue
            compact = reports[slug]
            columns = compact.get("columns")
            if (compact.get("date_iso") != item["date_iso"] or
                    (compact.get("metadata") or {}).get("hash_conteudo") != digest or
                    not isinstance(columns, list)):
                errors["summary_identity_mismatch"] += 1
                rows.append({**identity, "error": "summary_identity_mismatch"})
                continue
            diagnostic = analyze(raw, item, columns)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
            errors["source_or_reference_unreadable"] += 1
            rows.append({**identity, "error": "source_or_reference_unreadable"})
            continue
        counts["verified_sources"] += 1
        counts["raw_label_found"] += diagnostic["raw_label"]["label_matches"] > 0
        counts["visible_prefix_label_found"] += diagnostic["visible_prefix_label"]["label_matches"] > 0
        counts["source_title_found"] += diagnostic["source_title_found"]
        counts["title_years_differ"] += diagnostic["title_years_differ"]
        counts["scope_differs_without_display_title"] += diagnostic["scope_differs_without_display_title"]
        rows.append({**identity, **diagnostic})
    return {"ok": not errors, "scope": "source_evidence_read_only",
            "catalog_reports": len(index["reports"]), "header_prefix_bytes": HEADER_BYTES,
            "counts": dict(counts), "errors": dict(errors), "reports": rows,
            "parser_changed": False, "deployment_authorized": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        result = audit(args.root)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
        result = {"ok": False, "scope": "source_evidence_read_only", "error": "invalid_or_unreadable_inputs"}
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
