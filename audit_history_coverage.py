"""Read-only coverage audit of the retention-selected historical snapshots."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import re

from exercise_context import DEFAULT_SERIES_START, exercise_reference, series_start_date

SLUG = re.compile(r"[\w-]+", re.UNICODE)
SPECIAL = re.compile(r"\b(?:000|013|014)/20\d{2}\b")


class AuditInputError(ValueError):
    """Missing or invalid top-level input; do not include source data in errors."""


def read_object(path):
    raw = path.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("JSON object required")
    return value, len(raw)


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def snapshot_location(root, value, slug, date):
    if not isinstance(value, str):
        return None
    pattern = rf"data/snapshots/{re.escape(slug)}/{date.isoformat()}-([a-f0-9]{{12}})\.json"
    match = re.fullmatch(pattern, value)
    if not match:
        return None
    path = root / value
    try:
        if path.resolve() != path or not path.is_relative_to(root / "data" / "snapshots"):
            return None
    except (OSError, RuntimeError):
        return None
    return path, match.group(1)


def audit_history(root, before):
    root = Path(root).resolve()
    try:
        index, _ = read_object(root / "data/index.json")
        plan, _ = read_object(root / "data/retention-plan.json")
        cache, _ = read_object(root / "data/cache-index.json")
        if not isinstance(index.get("reports"), list) or not isinstance(plan.get("reports"), list):
            raise ValueError("report lists required")
    except (OSError, ValueError, TypeError) as error:
        raise AuditInputError("invalid_index_plan_or_cache") from error

    errors, years, months, indicated_years = Counter(), Counter(), Counter(), Counter()
    states = Counter(indicated=0, unconfirmed=0, ambiguous=0)
    selected, snapshots, plan_slugs, active_slugs = set(), set(), set(), set()
    by_report = {}
    count = older = audited = raw_bytes = special = missing_reference = 0
    first_date = last_date = None

    for report in plan["reports"]:
        if not isinstance(report, dict):
            errors["invalid_plan_report"] += 1
            continue
        slug, retained = report.get("slug"), report.get("retained")
        if not isinstance(slug, str) or not SLUG.fullmatch(slug) or not isinstance(retained, list):
            errors["invalid_plan_report"] += 1
            continue
        if slug in plan_slugs:
            errors["duplicate_plan_slug"] += 1
            continue
        plan_slugs.add(slug)
        if retained:
            active_slugs.add(slug)
        if report.get("retained_files") != len(retained):
            errors["report_retention_count_mismatch"] += 1
        for item in retained:
            count += 1
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                errors["invalid_selected_entry"] += 1
                continue
            key = item["path"]
            if key in selected:
                errors["duplicate_selected_path"] += 1
                continue
            selected.add(key)
            entry = cache.get(key)
            date = iso_date(item.get("date_iso"))
            if not isinstance(entry, dict):
                errors["missing_cache_entry"] += 1
                continue
            if date is None or entry.get("slug") != slug or entry.get("date_iso") != date.isoformat():
                errors["cache_identity_mismatch"] += 1
                continue
            years[str(date.year)] += 1
            first_date = date if first_date is None else min(first_date, date)
            last_date = date if last_date is None else max(last_date, date)
            prior = before is None or date < before
            if prior:
                older += 1
                months[date.isoformat()[:7]] += 1
                stats = by_report.setdefault(slug, {"selected": 0, "audited": 0, "indicated": 0,
                                                    "unconfirmed": 0, "ambiguous": 0})
                stats["selected"] += 1
            location = snapshot_location(root, entry.get("snapshot_path"), slug, date)
            if location is None:
                errors["invalid_snapshot_path"] += 1
                continue
            path, hash_prefix = location
            if path in snapshots:
                errors["duplicate_snapshot_path"] += 1
                continue
            snapshots.add(path)
            if not prior:
                continue  # Validate links for all selections; read only the requested historical subset.
            try:
                doc, size = read_object(path)
            except (OSError, ValueError, TypeError):
                errors["unreadable_historical_snapshot"] += 1
                continue
            metadata = doc.get("metadata")
            columns = doc.get("columns") or []
            if (not isinstance(metadata, dict) or not isinstance(columns, list)
                    or doc.get("date_iso") != date.isoformat() or doc.get("slug") not in (None, slug)
                    or not isinstance(metadata.get("hash_conteudo"), str)
                    or not metadata["hash_conteudo"].startswith(hash_prefix)):
                errors["snapshot_identity_mismatch"] += 1
                continue
            ref = exercise_reference(doc.get("title") or doc.get("category"), date, columns)
            state = ref["status"]
            audited += 1
            raw_bytes += size
            stats["audited"] += 1
            stats[state] += 1
            states[state] += 1
            if ref["year"] is not None:
                indicated_years[str(ref["year"])] += 1
            special += any(SPECIAL.search(str(column)) for column in columns)
            missing_reference += not bool(metadata.get("exercise_reference") or doc.get("exercise_reference"))

    catalog_slugs = [r.get("slug") for r in index["reports"] if isinstance(r, dict)]
    if (len(catalog_slugs) != len(index["reports"]) or any(not isinstance(s, str) for s in catalog_slugs)
            or len(set(s for s in catalog_slugs if isinstance(s, str))) != len(catalog_slugs)
            or set(s for s in catalog_slugs if isinstance(s, str)) != active_slugs):
        errors["catalog_retention_slug_mismatch"] += 1
    summary = plan.get("summary")
    if index.get("history_count") != count or not isinstance(summary, dict) or summary.get("retained_files") != count:
        errors["selected_count_mismatch"] += 1
    return {
        "before_extraction_date": before.isoformat() if before is not None else None,
        "scope": "all_selected" if before is None else "before_extraction_date", "selected_count": count,
        "unique_source_paths": len(selected), "unique_snapshot_paths": len(snapshots),
        "cache_entries": len(cache), "cache_unselected": len(set(cache) - selected),
        "selected_by_extraction_year": dict(sorted(years.items())),
        "first_selected_date": first_date.isoformat() if first_date else None,
        "last_selected_date": last_date.isoformat() if last_date else None,
        "historical": {"selected": older, "audited": audited, "raw_snapshot_bytes": raw_bytes,
                       "by_extraction_month": dict(sorted(months.items())), "by_report": by_report,
                       "exercise_states": dict(states), "indicated_years": dict(indicated_years),
                       "with_special_period_headers": special, "without_stored_exercise_reference": missing_reference},
        "errors": dict(errors), "ok": not errors,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--before", default=DEFAULT_SERIES_START, help="exclusive extraction-date threshold (YYYY-MM-DD)")
    selection.add_argument("--all-selected", action="store_true", help="read every retention-selected snapshot")
    args = parser.parse_args(argv)
    try:
        if not args.all_selected and iso_date(args.before) is None:
            raise ValueError("invalid date")
        result = audit_history(args.root, None if args.all_selected else series_start_date(args.before))
    except (AuditInputError, ValueError):
        print(json.dumps({"ok": False, "errors": {"invalid_input": 1}}))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
