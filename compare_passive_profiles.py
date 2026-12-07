"""E06r/E06s/E06w/E06x: compare measured disposable historical representations, not deploys."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from historical_catalog_pilot import stage_profile
from historical_publication_pilot import (
    EXPLORATORY_PROFILES, FULL_RETENTION_PROFILE, RECENT_PROFILE, RECENT_WINDOW_DAYS, WEEKLY_PROFILE,
    ProjectionError, profile_includes, report_dates, require, selected_records, strict_path,
)
from passive_package_pilot import MANIFEST, PROFILE, sha, transform_site
from publication_candidate import BUDGET, catalog, prepare_access_variant, prepare_candidate, read_json
from passive_route_compatibility import classify_routes, load_legacy_context

MONTHLY = "monthly"


def inventory(site, records, profile):
    """Read only hashes and representation metadata; do not export paths."""
    index = catalog(site)
    current_dates = report_dates(index)
    chosen = [r for r in records if profile_includes(profile, r, current_dates=current_dates)]
    manifest = read_json(site, MANIFEST)
    entries = manifest["entries"]
    views = {entry["source_path"]: entry for entry in entries}
    require(len(views) == len(entries), "duplicate_manifest_entry")
    current = {row["json_path"] for row in index["reports"]}
    snapshots = {row["snapshot"] for row in chosen}
    require(len(snapshots) == len(chosen) and not current & snapshots
            and index["history_count"] == len(snapshots), "invalid_profile_inventory")
    docs = {p: sha(strict_path(site, p).read_bytes()) for p in current | snapshots}
    return {"views": views, "current": current, "snapshots": snapshots, "docs": docs}


def verify_overlap(monthly, expanded):
    require(monthly["current"] == expanded["current"]
            and monthly["snapshots"] <= expanded["snapshots"]
            and monthly["views"].keys() <= expanded["views"].keys()
            and monthly["docs"].keys() <= expanded["docs"].keys(), "profiles_not_nested")
    require(all(expanded["views"][path] == entry for path, entry in monthly["views"].items())
            and all(expanded["docs"][path] == digest for path, digest in monthly["docs"].items()),
            "overlapping_identity_changed")
    return {"shared_source_representations": len(monthly["views"]),
            "shared_current_documents": len(monthly["current"]),
            "shared_historical_documents": len(monthly["snapshots"]),
            "shared_document_hashes_equal": len(monthly["docs"])}


def summarize(historical, passive):
    retained = historical["retention_selected_positions"]
    chosen = passive["historical_snapshots"]
    baseline = historical["package_footprint"]
    measured = passive["package_footprint"]
    require(historical["ok"] and passive["ok"] and type(retained) is int
            and 0 < chosen <= retained and chosen == historical["selected_individual_snapshots"]
            and passive["deployment_authorized"] is False, "invalid_profile_measurement")
    return {
        "retention_selected_positions": retained,
        "individual_snapshots": chosen,
        "positions_without_individual_snapshot": retained-chosen,
        "individual_snapshot_coverage_pct": round(100*chosen/retained, 2),
        "current_reports": passive["current_reports"],
        "source_representations": passive["source_interstitials"],
        "catalog_links_verified": passive["catalog_links_verified"],
        "baseline_file_bytes": baseline["file_bytes"],
        "baseline_simulated_gzip_bytes": baseline["gzip_bytes"],
        "passive_file_bytes": measured["file_bytes"],
        "passive_simulated_gzip_bytes": measured["gzip_bytes"],
        "file_bytes_saved": baseline["file_bytes"]-measured["file_bytes"],
        "simulated_gzip_bytes_saved": baseline["gzip_bytes"]-measured["gzip_bytes"],
        "planning_budget_headroom_bytes": BUDGET-measured["file_bytes"],
        "baseline_fits_1gb_planning_budget": baseline["file_bytes"] <= BUDGET,
        "passive_fits_1gb_planning_budget": measured["file_bytes"] <= BUDGET,
        "package_files": measured["files"],
        "browser_checks": passive["browser"]["checks"] if passive["browser"] else 0,
        "browser_passed": passive["browser"]["passed"] if passive["browser"] else None,
        "source_link_labels_in_js_reviewed": passive["source_link_labels_in_js_reviewed"],
        "recognized_identifier_occurrences": passive["recognized_identifier_occurrences"],
        "ok": True,
    }


def marginal_cost(monthly, expanded):
    require(monthly["retention_selected_positions"] == expanded["retention_selected_positions"]
            and monthly["current_reports"] == expanded["current_reports"]
            and monthly["individual_snapshots"] <= expanded["individual_snapshots"]
            and monthly["source_representations"] <= expanded["source_representations"],
            "incomparable_profile_measurements")
    extra = expanded["individual_snapshots"]-monthly["individual_snapshots"]
    raw = expanded["passive_file_bytes"]-monthly["passive_file_bytes"]
    gzip = expanded["passive_simulated_gzip_bytes"]-monthly["passive_simulated_gzip_bytes"]
    return {
        "additional_individual_snapshots": extra,
        "additional_source_representations": expanded["source_representations"]-monthly["source_representations"],
        "additional_file_bytes": raw,
        "additional_simulated_gzip_bytes": gzip,
        "average_marginal_file_bytes_per_additional_snapshot": round(raw/extra, 2) if extra else None,
        "additional_coverage_pct_points": round(100*extra/monthly["retention_selected_positions"], 2),
    }


def evaluate(root, scratch, *, include_weekly=False, include_all_retained=False,
             include_recent_window=False, audit_routes=False):
    include_weekly = include_weekly or include_all_retained or include_recent_window
    original_index, records = selected_records(root, include_weekly=include_weekly,
                                               include_all_retained=include_all_retained,
                                               include_recent_window=include_recent_window)
    legacy_context = load_legacy_context(root) if audit_routes else None
    original, baseline, site = (scratch/p for p in ("operational", "access", "historical"))
    operational = prepare_candidate(root, original)
    require(operational["technical_gate_passed"], "operational_baseline_failed")
    access, _ = prepare_access_variant(original, baseline)
    require(access["unmodified_root_reports"] == 0, "root_reports_not_all_access_pages")
    # Retain a single historical tree at a time.
    shutil.rmtree(original)
    results = {}
    inventories = {}
    profiles = (MONTHLY, PROFILE, WEEKLY_PROFILE) if include_weekly else (MONTHLY, PROFILE)
    if include_recent_window:
        profiles += (RECENT_PROFILE,)
    if include_all_retained:
        profiles += (FULL_RETENTION_PROFILE,)
    for profile in profiles:
        exploratory = profile in EXPLORATORY_PROFILES
        historical = stage_profile(root, baseline, site, records, profile,
                                   allow_oversize_measurement=exploratory)
        require(historical["ok"], "historical_baseline_failed")
        passive = transform_site(site, scratch, records, profile=profile, check_browser=True,
                                 allow_oversize_measurement=exploratory)
        require(passive["ok"], "passive_profile_failed")
        results[profile] = summarize(historical, passive)
        inventories[profile] = inventory(site, records, profile)
        if audit_routes:
            results[profile]["route_compatibility"] = classify_routes(
                site, original_index, *legacy_context, inventories[profile])
        shutil.rmtree(site)
    overlap = verify_overlap(inventories[MONTHLY], inventories[PROFILE])
    result = {"scope": "disposable_passive_profile_comparison_not_deployed",
            "deployment_authorized": False, "profiles": results,
            "overlap": overlap, "marginal": marginal_cost(results[MONTHLY], results[PROFILE]),
            "planning_budget_bytes": BUDGET, "package_persisted": False,
            "coverage_is_retention_plan_not_accounting_close": True,
            "complete_legacy_urls_preserved": False, "complete_snapshots_api_restored": False,
            "real_source_html_executed": False, "ok": True}
    if include_weekly:
        result["weekly_expansion"] = {
            "overlap": verify_overlap(inventories[PROFILE], inventories[WEEKLY_PROFILE]),
            "marginal": marginal_cost(results[PROFILE], results[WEEKLY_PROFILE]),
            "passive_budget_gate_passed": results[WEEKLY_PROFILE]["passive_fits_1gb_planning_budget"],
        }
        # Report the measured footprint even if the expanded passive tree is over budget.
        result["ok"] = result["weekly_expansion"]["passive_budget_gate_passed"]
    if include_recent_window:
        recent = results[RECENT_PROFILE]
        current_dates = report_dates(original_index)
        current_snapshots = sum(r["current"] for r in records
                                if profile_includes(RECENT_PROFILE, r, current_dates=current_dates))
        require(current_snapshots == recent["current_reports"], "incomplete_recent_current_selection")
        result["recent_window_expansion"] = {
            "window_days_including_current_extraction": RECENT_WINDOW_DAYS,
            "current_report_snapshots": current_snapshots,
            "overlap": verify_overlap(inventories[WEEKLY_PROFILE], inventories[RECENT_PROFILE]),
            "marginal": marginal_cost(results[WEEKLY_PROFILE], recent),
            "passive_budget_gate_passed": recent["passive_fits_1gb_planning_budget"],
        }
        result["ok"] = result["ok"] and result["recent_window_expansion"]["passive_budget_gate_passed"]
    if include_all_retained:
        full = results[FULL_RETENTION_PROFILE]
        require(full["individual_snapshots"] == full["retention_selected_positions"]
                and full["positions_without_individual_snapshot"] == 0,
                "incomplete_full_retention_measurement")
        result["full_retention_expansion"] = {
            "overlap": verify_overlap(inventories[WEEKLY_PROFILE], inventories[FULL_RETENTION_PROFILE]),
            "marginal": marginal_cost(results[WEEKLY_PROFILE], full),
            "passive_budget_gate_passed": full["passive_fits_1gb_planning_budget"],
        }
        if include_recent_window:
            result["full_retention_expansion"]["recent_overlap"] = verify_overlap(
                inventories[RECENT_PROFILE], inventories[FULL_RETENTION_PROFILE])
        result["ok"] = result["ok"] and result["full_retention_expansion"]["passive_budget_gate_passed"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--include-weekly", action="store_true", help="Also measure the experimental weekly expansion")
    parser.add_argument("--include-all-retained", action="store_true", help="Also measure every position in the retention plan")
    parser.add_argument("--include-recent-window", action="store_true", help="Also measure weekly plus the recent window")
    parser.add_argument("--audit-routes", action="store_true", help="Compare actual staged routes against tracked legacy paths")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="ebh-passive-comparison-") as directory:
            result = evaluate(args.root.resolve(), Path(directory), include_weekly=args.include_weekly,
                              include_all_retained=args.include_all_retained,
                              include_recent_window=args.include_recent_window, audit_routes=args.audit_routes)
    except ProjectionError as error:
        result = {"scope": "disposable_passive_profile_comparison_not_deployed",
                  "deployment_authorized": False, "ok": False, "error": str(error)}
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        result = {"scope": "disposable_passive_profile_comparison_not_deployed",
                  "deployment_authorized": False, "ok": False, "error": "invalid_or_unreadable_stage"}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
