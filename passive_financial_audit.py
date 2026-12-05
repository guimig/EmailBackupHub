"""E06o: compare existing financial parser against in-memory passive projection.

The original HTML is parsed as data, never executed. No source, cell, metric
value, identifier, URL or path is emitted. No generated data is modified.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from bs4 import BeautifulSoup

from audit_migration_readiness import ALL_PROFILES, selected_paths
from data_generator import (
    annotate_metrics, apply_column_names_to_data, apply_report_overrides,
    extract_date, extract_title, normalize_table, pick_table, quality_result,
)
from exercise_context import exercise_fields
from historical_publication_pilot import ProjectionError, require, selected_records, strict_path
from passive_table_pilot import Unsupported, project
from publication_candidate import mask_html, source_hashes

FIELDS = ("columns", "rows", "totals", "row_types", "quality", "metrics", "metrics_meta")
EVIDENCE = ("title", "date", "date_issue", "exercise")


def financial_model(slug, grid, depth):
    columns, rows, totals, row_types, issues = normalize_table(grid, depth)
    columns, rows, totals, row_types = apply_column_names_to_data(
        slug, columns, rows, totals, row_types)
    return annotate_metrics({"slug": slug, "columns": columns, "rows": rows,
                             "totals": totals, "row_types": row_types,
                             "quality": quality_result(issues)})


def evidence(soup, text, slug, path, columns):
    title = apply_report_overrides(slug, extract_title(soup, path))
    date, issue = extract_date(text, path)
    return {"title": title, "date": date.isoformat(), "date_issue": issue,
            "exercise": exercise_fields(title, date, columns)}


def compare_source(raw, slug, path):
    masked = mask_html(raw)
    projected, _ = project(masked)
    source_text = raw.decode("utf-8", errors="strict")
    source = BeautifulSoup(masked.decode("utf-8", errors="strict"), "html.parser")
    passive = BeautifulSoup(projected, "html.parser")
    grid, depth = pick_table(source, include_header_depth=True)
    other_grid, other_depth = pick_table(passive, include_header_depth=True)
    original = financial_model(slug, grid, depth)
    candidate = financial_model(slug, other_grid, other_depth)
    # Diagnostic counterfactual only. The original structural header depth is
    # not derived by the passive document; it must not silently be assumed.
    assisted = (candidate if other_depth == depth else
                financial_model(slug, other_grid, depth))
    src_evidence = evidence(source, source_text, slug, path, original["columns"])
    dst_evidence = evidence(passive, projected, slug, path, candidate["columns"])
    assisted_evidence = evidence(passive, projected, slug, path, assisted["columns"])
    fields = {key: original[key] == candidate[key] for key in FIELDS}
    guided = {key: original[key] == assisted[key] for key in FIELDS}
    ev = {key: src_evidence[key] == dst_evidence[key] for key in EVIDENCE}
    guided_ev = {key: src_evidence[key] == assisted_evidence[key] for key in EVIDENCE}
    return {
        "grid_equal": grid == other_grid,
        "header_depth_equal": depth == other_depth,
        "source_structural_header": depth > 0,
        "financial_fields_equal": all(fields.values()),
        "financial_and_evidence_equal": all(fields.values()) and all(ev.values()),
        "with_original_header_depth_financial_fields_equal": all(guided.values()),
        "with_original_header_depth_financial_and_evidence_equal": all(guided.values()) and all(guided_ev.values()),
        "metric_keys_equal": set(original["metrics"]) == set(candidate["metrics"]),
        "metric_values_equal": fields["metrics"],
        "assisted_metric_values_equal": guided["metrics"],
        "source_has_metrics": bool(original["metrics"]),
        "equal_field_" + "columns": fields["columns"],
        **{"equal_field_" + k: v for k, v in fields.items()},
        **{"equal_evidence_" + k: v for k, v in ev.items()},
        **{"assisted_equal_field_" + k: v for k, v in guided.items()},
        **{"assisted_equal_evidence_" + k: v for k, v in guided_ev.items()},
    }


def audit(root, index, records, *, current_only=False):
    sources, _, expected = selected_paths(index, records)
    names = ("operational",) if current_only else ALL_PROFILES
    if current_only:
        expected = {p: d for p, d in expected.items() if p in sources["operational"]}
    totals = {name: Counter() for name in names}
    rejected = {name: Counter() for name in names}
    errors = {name: Counter() for name in names}
    for relative, digest in sorted(expected.items()):
        membership = [name for name in names if relative in sources[name]]
        for name in membership:
            totals[name]["attempted"] += 1
        try:
            path = strict_path(root, relative)
            require(path.is_file(), "source_missing")
            raw = path.read_bytes()
            require(digest in source_hashes(raw), "source_hash_mismatch")
            result = compare_source(raw, path.parent.name, path)
        except Unsupported:
            for name in membership:
                rejected[name]["projection_not_supported"] += 1
            continue
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, ArithmeticError):
            for name in membership:
                errors[name]["source_or_comparison_failed"] += 1
            continue
        for name in membership:
            totals[name]["compared"] += 1
            for key, value in result.items():
                totals[name][key] += int(value)
    profiles = {}
    for name in names:
        count = totals[name]
        complete = (count["attempted"] == len(sources[name])
                    and count["compared"] + sum(rejected[name].values()) == len(sources[name])
                    and not errors[name])
        profiles[name] = {
            "expected_files": len(sources[name]), **count,
            "rejected": dict(rejected[name]), "errors": dict(errors[name]),
            "assessment_complete": complete,
            "all_financial_and_evidence_equal": complete
                and count["financial_and_evidence_equal"] == len(sources[name]),
            "original_header_depth_is_external_evidence": True,
        }
    return profiles


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--current-only", action="store_true")
    args = p.parse_args()
    try:
        root = args.root.resolve()
        index, records = selected_records(root)
        profiles = audit(root, index, records, current_only=args.current_only)
        result = {"scope": "read_only_passive_financial_parser_comparison",
                  "deployment_authorized": False,
                  "source_executed_or_financial_data_written": False,
                  "profiles": profiles,
                  "ok": all(p["assessment_complete"] for p in profiles.values())}
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        result = {"scope": "read_only_passive_financial_parser_comparison",
                  "deployment_authorized": False, "ok": False,
                  "error": "invalid_or_unreadable_input"}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
