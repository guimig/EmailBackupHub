"""Read-only historical horizon projection using the existing series builder."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import re
import subprocess

from audit_exercise_series import SLUG, audit as audit_series, scope
from audit_history_coverage import iso_date, snapshot_location
from dashboard_summary import build_dashboard_core, compact_series
from data_generator import build_series
from exercise_context import series_start_date
from privacy_redaction import redact_public_value

HASH = re.compile(r"[a-f0-9]{64}")


class PilotError(ValueError):
    """Fixed diagnostic code; never include source content or paths."""


def require(condition, code):
    if not condition:
        raise PilotError(code)


def read(root, relative):
    path = root / relative
    require(path.resolve() == path and path.is_relative_to(root), "unsafe_input_path")
    raw = path.read_bytes()
    doc = json.loads(raw)
    require(isinstance(doc, dict), "invalid_input_object")
    return doc, len(raw)


def byte_size(value):
    # Same serialization as publication_io.write_json; no file is written.
    return len(json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8"))


def point_identity(point):
    date = iso_date(point.get("date_iso"))
    digest = point.get("hash_conteudo")
    require(date is not None and isinstance(digest, str) and HASH.fullmatch(digest),
            "invalid_published_identity")
    return date, digest[:12]


def core_projection(index, summary, projected_summary):
    before = build_dashboard_core(index, summary)
    after = build_dashboard_core(index, projected_summary)
    require(set(before["reports"]) == set(after["reports"]), "core_coverage_mismatch")
    for slug, old in before["reports"].items():
        new = after["reports"][slug]
        if slug != "restos-a-pagar-rap":
            require(new == old, "current_core_report_changed")
            continue
        require({k: v for k, v in old.items() if k != "series_data"} ==
                {k: v for k, v in new.items() if k != "series_data"}, "rap_current_fields_changed")
        old_points, new_points = old["series_data"]["series"], new["series_data"]["series"]
        require(len(new_points) >= len(old_points) and
                (not old_points or new_points[-len(old_points):] == old_points), "rap_history_changed")
    return before, after


def measure_core(root, index, summary, projected_summary):
    before, after = core_projection(index, summary, projected_summary)
    def size(doc):
        return len(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))

    actual_path = root / "data/dashboard-core.json"
    actual_bytes = None
    if actual_path.exists() or actual_path.is_symlink():
        actual, actual_bytes = read(root, "data/dashboard-core.json")
        require(actual == before, "published_core_mismatch")

    # Values and source evidence pass through stdin only. Never print raw input,
    # child errors, provenance or financial data.
    result = subprocess.run(["node", str(root / "tests/horizon_core_equivalence.cjs"), str(root)],
                            input=json.dumps({"before": before, "after": after}), text=True,
                            capture_output=True, timeout=90)
    require(result.returncode == 0, "horizon_core_equivalence_failed")
    checked = json.loads(result.stdout)
    require(isinstance(checked, dict) and checked.get("ok") is True and
            type(checked.get("checks")) is int and checked["checks"] > 0 and
            type(checked.get("rap_diagnostic_changes")) is int and
            checked["rap_diagnostic_changes"] == 0, "invalid_core_equivalence_result")
    keys = {"other_positions", "incomplete_positions", "unverified_identity_positions"}
    for name in ("rap_history_before", "rap_history_after"):
        history = checked.get(name)
        require(isinstance(history, dict) and set(history) == keys and
                all(type(value) is int and value >= 0 for value in history.values()) and
                history["incomplete_positions"] <= history["other_positions"],
                "invalid_rap_history_summary")
    require(all(checked["rap_history_after"][key] >= checked["rap_history_before"][key]
                for key in keys), "rap_history_quality_lost")
    current, proposed = size(before), size(after)
    return {"published_core_present": actual_bytes is not None, "published_core_bytes": actual_bytes,
            "core_bytes_before": current, "core_bytes_projected": proposed,
            "core_bytes_delta": proposed - current, "within_500kb_target": proposed <= 500000,
            "equivalence_checks": checked["checks"], "rap_diagnostic_changes": checked["rap_diagnostic_changes"],
            "rap_history_before": checked["rap_history_before"],
            "rap_history_after": checked["rap_history_after"],
            "current_financial_results_preserved": True}


def project(root, target, *, check_core=False):
    root = Path(root).resolve()
    target = series_start_date(target.isoformat())
    require(audit_series(root)["ok"], "invalid_published_series")
    index, _ = read(root, "data/index.json")
    plan, _ = read(root, "data/retention-plan.json")
    cache, _ = read(root, "data/cache-index.json")
    summary, summary_bytes = read(root, "data/dashboard-summary.json")
    catalog = {entry["slug"]: entry for entry in index["reports"]}
    require(isinstance(summary.get("reports"), dict) and
            set(summary["reports"]) == set(catalog) and bool(index.get("generated_at")) and
            summary.get("generated_at") == index["generated_at"],
            "summary_catalog_mismatch")
    require(isinstance(plan.get("reports"), list), "invalid_retention_plan")
    projected_summary = {**summary, "reports": dict(summary["reports"])}
    report_stats, plan_slugs, source_paths, snapshot_paths = {}, set(), set(), set()
    extra_scopes = Counter()
    selected = existing_count = added_count = excluded_count = before_bytes = after_bytes = 0
    omitted_snapshot_bytes = 0
    cutoffs = set()

    for entry in plan["reports"]:
        slug, retained = entry["slug"], entry["retained"]
        require(isinstance(slug, str) and SLUG.fullmatch(slug) and slug not in plan_slugs
                and isinstance(retained, list) and entry.get("retained_files") == len(retained),
                "invalid_retention_report")
        plan_slugs.add(slug)
        if not retained:
            require(slug not in catalog, "empty_published_report")
            continue
        require(slug in catalog, "missing_published_report")
        published, size = read(root, f"data/series/{slug}.json")
        cutoff = iso_date(published.get("series_min_date"))
        require(cutoff is not None and target <= cutoff, "target_after_published_cutoff")
        cutoffs.add(cutoff.isoformat())
        points = published["series"]
        compact = summary["reports"][slug]
        require(isinstance(compact, dict) and compact.get("series_data") == compact_series(published),
                "compact_series_mismatch")
        expected = Counter()
        omitted = excluded = 0
        additional = []
        for item in retained:
            selected += 1
            source, date = item["path"], iso_date(item.get("date_iso"))
            require(isinstance(source, str) and source not in source_paths and date is not None,
                    "duplicate_or_invalid_source")
            source_paths.add(source)
            cached = cache.get(source)
            require(isinstance(cached, dict) and cached.get("slug") == slug and
                    cached.get("date_iso") == date.isoformat(), "cache_identity_mismatch")
            location = snapshot_location(root, cached.get("snapshot_path"), slug, date)
            require(location is not None, "invalid_snapshot_path")
            path, prefix = location
            require(path not in snapshot_paths, "duplicate_snapshot")
            snapshot_paths.add(path)
            if date >= cutoff:
                expected[(date, prefix)] += 1
                continue
            omitted += 1
            if date < target:
                excluded += 1
                continue
            doc, raw_size = read(root, path.relative_to(root))
            metadata = doc.get("metadata")
            require(isinstance(metadata, dict) and doc.get("slug") == slug and
                    doc.get("date_iso") == date.isoformat() and
                    isinstance(metadata.get("hash_conteudo"), str) and
                    HASH.fullmatch(metadata["hash_conteudo"]) and
                    metadata["hash_conteudo"].startswith(prefix) and
                    isinstance(doc.get("columns"), list),
                    "snapshot_identity_mismatch")
            # Run the actual generator on the additional snapshot. Existing
            # published positions are kept verbatim; no reparse of HTML.
            single = redact_public_value(build_series(slug, [doc], target))
            require(len(single["series"]) == 1, "unexpected_pilot_series")
            point = single["series"][0]
            require(point_identity(point) == (date, prefix), "pilot_identity_mismatch")
            extra_scopes[scope(point["exercise_reference"], date)] += 1
            additional.append(point)
            omitted_snapshot_bytes += raw_size
        require(Counter(point_identity(p) for p in points) == expected,
                "published_selection_mismatch")
        require(omitted == published["omitted_before_min_date"], "omitted_count_mismatch")
        additional.sort(key=lambda p: p["date_iso"])
        candidate = {**published, "series_min_date": target.isoformat(),
                     "omitted_before_min_date": excluded, "series": additional + points}
        projected_summary["reports"][slug] = {**compact, "series_data": compact_series(candidate)}
        candidate_size = byte_size(candidate)
        before_bytes += size
        after_bytes += candidate_size
        existing_count += len(points)
        added_count += len(additional)
        excluded_count += excluded
        report_stats[slug] = {"existing": len(points), "additional": len(additional),
                              "still_excluded": excluded, "series_bytes_before": size,
                              "series_bytes_projected": candidate_size}

    require(set(report_stats) == set(catalog) and selected == index.get("history_count") and
            selected == plan.get("summary", {}).get("retained_files") and
            selected == existing_count + added_count + excluded_count, "selection_count_mismatch")
    require(len(cutoffs) == 1, "mixed_published_cutoffs")
    projected_bytes = byte_size(projected_summary)
    result = {"ok": True, "scope": "read_only_projection_not_deployed",
            "published_cutoff": next(iter(cutoffs)), "candidate_cutoff": target.isoformat(),
            "reports": len(report_stats), "selected": selected,
            "existing_positions_preserved": existing_count, "additional_positions": added_count,
            "still_excluded": excluded_count, "additional_scope_counts": dict(sorted(extra_scopes.items())),
            "additional_snapshot_bytes_read": omitted_snapshot_bytes,
            "series_bytes_before": before_bytes, "series_bytes_projected": after_bytes,
            "series_bytes_delta": after_bytes - before_bytes,
            "summary_bytes_before": summary_bytes, "summary_bytes_projected": projected_bytes,
            "summary_bytes_delta": projected_bytes - summary_bytes,
            "by_report": report_stats, "deployment_authorized": False}
    if check_core:
        result["dashboard_core"] = measure_core(root, index, summary, projected_summary)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--check-core", action="store_true", help="also measure core and browser metric equivalence")
    args = parser.parse_args(argv)
    try:
        target = iso_date(args.start)
        require(target is not None, "invalid_target_date")
        result = project(args.root, target, check_core=args.check_core)
    except PilotError as error:
        result = {"ok": False, "scope": "read_only_projection_not_deployed", "error": str(error)}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, IndexError, subprocess.TimeoutExpired):
        result = {"ok": False, "scope": "read_only_projection_not_deployed", "error": "invalid_or_unreadable_input"}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
