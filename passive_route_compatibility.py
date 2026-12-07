"""E06t: count actual route compatibility in a disposable passive tree.

A served path is not an original document. Git paths are not live HTTP evidence.
Only aggregate counts leave this module; neither HTML is executed nor exported.
"""
from pathlib import Path

from audit_migration_readiness import LegacyLinks, tracked_paths
from historical_publication_pilot import require, strict_path
from passive_package_pilot import REPRESENTATION, sha, verify_interstitial, view_path
from publication_candidate import catalog, verify_access_page


def scoped_files(site, prefix):
    folder = strict_path(site, prefix)
    if not folder.exists():
        return set()
    require(folder.is_dir(), "invalid_route_scope")
    result = set()
    for path in folder.rglob("*"):
        require(not path.is_symlink() and path.resolve().is_relative_to(site), "unsafe_route_scope")
        if path.is_dir():
            continue
        require(path.is_file(), "invalid_route_scope_entry")
        result.add(path.relative_to(site).as_posix())
    return result


def load_legacy_context(root):
    return tracked_paths(root), strict_path(root, "relatorios.html").read_text(encoding="utf-8")


def classify_routes(site, original_index, tracked, legacy_html, inventory):
    site = Path(site).resolve()
    index = catalog(site)
    marker = index.get("publication") or {}
    require(marker.get("source_representation") == REPRESENTATION
            and marker.get("source_html_available") is False
            and marker.get("deployment_authorized") is False,
            "not_passive_route_candidate")
    require(index.get("api") == {k: v for k, v in original_index.get("api", {}).items() if k != "snapshots"}
            and marker.get("complete_snapshots_api") is False,
            "unexpected_api_route_contract")
    legacy = LegacyLinks()
    legacy.feed(legacy_html)
    legacy.close()
    require(bool(legacy.source_paths), "empty_legacy_source_catalog")
    tracked = set(tracked)
    tracked_sources = {p for p in tracked if p.startswith("emails/") and p.endswith(".html")}
    tracked_snapshots = {p for p in tracked if p.startswith("data/snapshots/") and p.endswith(".json")}
    expected_sources = set(inventory["views"])
    expected_snapshots = set(inventory["snapshots"])
    require(expected_sources == scoped_files(site, "emails")
            and expected_snapshots == scoped_files(site, "data/snapshots")
            and expected_sources <= tracked_sources and expected_snapshots <= tracked_snapshots,
            "unexpected_or_untracked_historical_route")
    require(index.get("history_count") == len(expected_snapshots)
            and index.get("archive_history_count") == original_index.get("history_count"),
            "route_history_count_mismatch")

    expected_views = set()
    for source, entry in inventory["views"].items():
        view = view_path(source)
        require(entry.get("source_path") == source and entry.get("view_path") == view
                and entry.get("source_html_available") is False and entry.get("view_is_original") is False
                and view not in expected_views, "invalid_route_representation")
        expected_views.add(view)
        stub = strict_path(site, source).read_bytes()
        require(sha(stub) == entry["interstitial_sha256"]
                and sha(strict_path(site, view).read_bytes()) == entry["view_sha256"],
                "route_representation_hash_mismatch")
        verify_interstitial(site, source, view, stub)
    require(expected_views == scoped_files(site, "data/views"), "unexpected_derived_route")

    def current_identity(report):
        return tuple(report[key] for key in ("slug", "html_path", "json_path", "series_path", "date_iso"))
    require({current_identity(r) for r in index["reports"]} ==
            {current_identity(r) for r in original_index["reports"]}, "current_route_identity_changed")
    roots, current_json, series = set(), set(), set()
    for report in index["reports"]:
        root_page = report["slug"] + ".html"
        payload = strict_path(site, root_page).read_bytes()
        require(b'data-pilot-access-page="1"' in payload, "root_not_static_access_route")
        verify_access_page(site, report, payload)
        roots.add(root_page)
        current_json.add(report["json_path"])
        series.add(report["series_path"])
        require(report["html_path"] in expected_sources, "current_source_route_missing")
    require(current_json == inventory["current"]
            and (roots | current_json | series) <= tracked
            and all(strict_path(site, p).is_file() for p in roots | current_json | series),
            "current_route_unavailable")
    linked_existing = legacy.source_paths & tracked_sources
    linked_roots = legacy.root_paths & tracked
    snapshot_count = len(tracked_snapshots)
    return {
        "scope": "actual_disposable_tree_vs_tracked_legacy_routes",
        "legacy_catalog_unique_source_links": len(legacy.source_paths),
        "legacy_invalid_source_links": legacy.invalid_source_links,
        "legacy_source_links_not_tracked": len(legacy.source_paths - tracked_sources),
        "legacy_tracked_source_links": len(linked_existing),
        "legacy_tracked_source_links_with_interstitial": len(linked_existing & expected_sources),
        "legacy_tracked_source_links_absent": len(linked_existing - expected_sources),
        "legacy_tracked_source_links_with_original_html": 0,
        "all_tracked_source_html_paths": len(tracked_sources),
        "all_tracked_source_paths_with_interstitial": len(expected_sources),
        "all_tracked_source_paths_absent": len(tracked_sources - expected_sources),
        "derived_view_routes_verified": len(expected_views),
        "interstitial_routes_not_linked_by_legacy_catalog": len(expected_sources - legacy.source_paths),
        "tracked_snapshot_json_paths": snapshot_count,
        "tracked_snapshot_json_paths_present": len(expected_snapshots),
        "tracked_snapshot_json_paths_absent": len(tracked_snapshots - expected_snapshots),
        "tracked_snapshot_route_coverage_pct": round(100 * len(expected_snapshots) / snapshot_count, 2) if snapshot_count else None,
        "retention_plan_positions": original_index["history_count"],
        "retention_positions_with_individual_snapshot": len(expected_snapshots),
        "legacy_catalog_root_report_links": len(legacy.root_paths),
        "legacy_root_links_not_tracked": len(legacy.root_paths - tracked),
        "legacy_tracked_root_links_with_static_access_page": len(linked_roots & roots),
        "legacy_tracked_root_links_absent": len(linked_roots - roots),
        "current_root_access_pages": len(roots),
        "current_json_routes": len(current_json),
        "current_series_routes": len(series),
        "complete_snapshots_api_restored": False,
        "live_http_availability_verified": False,
        "client_usage_or_original_download_equivalence_verified": False,
        "original_custody_or_restoration_verified": False,
        "deployment_authorized": False,
        "ok": True,
    }
