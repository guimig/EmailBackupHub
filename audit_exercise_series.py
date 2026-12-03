"""Audit published extraction series by evidenced exercise, without financial values."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import re


SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
STATES = {"indicated", "unconfirmed", "ambiguous"}


def read_object(path):
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError("expected object")
    return result


def date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid date")
    return dt.date.fromisoformat(value)


def scope(ref, extracted):
    if not isinstance(ref, dict):
        raise ValueError("missing reference")
    state, year = ref.get("status"), ref.get("year")
    evidence = ref.get("evidence_years")
    if (state not in STATES or not isinstance(evidence, list)
            or any(type(y) is not int or not 2000 <= y <= 2099 for y in evidence)
            or sorted(set(evidence)) != evidence or ref.get("report_date_year") != extracted.year):
        raise ValueError("invalid reference")
    if state == "indicated" and type(year) is int and evidence == [year]:
        return str(year)
    if year is None and ((state == "unconfirmed" and not evidence)
                         or (state == "ambiguous" and len(evidence) > 1)):
        return state
    raise ValueError("contradictory reference")


def audit(root):
    root = Path(root).resolve()
    errors, counts = Counter(), Counter()
    reports, seen = {}, set()
    published = omitted = 0
    try:
        index = read_object(root / "data/index.json")
        catalog = index["reports"]
        if not isinstance(catalog, list):
            raise ValueError("invalid catalog")
    except (OSError, ValueError, KeyError, TypeError):
        return {"ok": False, "errors": {"invalid_index": 1}}
    for entry in catalog:
        if not isinstance(entry, dict):
            errors["invalid_entry"] += 1
            continue
        slug = entry.get("slug")
        if not isinstance(slug, str) or not SLUG.fullmatch(slug) or slug in seen:
            errors["invalid_or_duplicate_slug"] += 1
            continue
        seen.add(slug)
        relative = f"data/series/{slug}.json"
        path = root / relative
        try:
            if entry.get("series_path") != relative or path.resolve() != path:
                raise ValueError("unsafe path")
            series = read_object(path)
            cutoff = date(series.get("series_min_date"))
            points, excluded = series.get("series"), series.get("omitted_before_min_date")
            if (series.get("slug") != slug or series.get("series_date_basis") != "report_extraction"
                    or cutoff < dt.date(2024, 1, 1) or not isinstance(points, list)
                    or type(excluded) is not int or excluded < 0):
                raise ValueError("invalid series")
            latest = date(entry.get("date_iso"))
            metadata = entry.get("metadata")
            if not isinstance(metadata, dict):
                raise ValueError("invalid metadata")
            latest_scope = scope(metadata.get("exercise_reference"), latest)
        except (OSError, ValueError, TypeError, RuntimeError):
            errors["invalid_series_or_catalog_reference"] += 1
            continue
        groups, last_scopes = {}, set()
        previous = None
        published += len(points)
        omitted += excluded
        for point in points:
            try:
                if not isinstance(point, dict):
                    raise ValueError("invalid point")
                extracted = date(point.get("date_iso"))
                key = scope(point.get("exercise_reference"), extracted)
                if extracted < cutoff or extracted > latest or (previous and extracted < previous):
                    raise ValueError("date outside extraction order")
            except (ValueError, TypeError):
                errors["invalid_point"] += 1
                continue
            previous = extracted
            counts[key] += 1
            iso = extracted.isoformat()
            group = groups.setdefault(key, {"count": 0, "first_extraction": iso, "last_extraction": iso})
            group["count"] += 1
            group["last_extraction"] = iso
            if extracted == latest:
                last_scopes.add(key)
        if latest >= cutoff and latest_scope not in last_scopes:
            errors["latest_scope_not_in_series"] += 1
        years = sorted(k for k in groups if k.isdigit())
        recurring = metadata.get("periodicidade") in {"diaria", "mensal"}
        reports[slug] = {
            "published": len(points), "omitted": excluded, "groups": groups,
            "multiple_indicated_exercises": len(years) > 1,
            "latest_extraction": latest.isoformat(), "latest_scope": latest_scope,
            "recurring_prior_exercise": recurring and latest_scope.isdigit() and int(latest_scope) < latest.year,
        }
    if index.get("history_count") != published + omitted:
        errors["history_count_mismatch"] += 1
    return {"ok": not errors, "errors": dict(errors), "report_count": len(reports),
            "published": published, "omitted": omitted, "scope_counts": dict(sorted(counts.items())),
            "reports": reports}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    result = audit(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
