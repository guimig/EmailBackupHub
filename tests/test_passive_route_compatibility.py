"""Synthetic route compatibility, including absent, stale and changed resources."""
from pathlib import Path
import tempfile
import unittest

from compare_passive_profiles import inventory
from historical_publication_pilot import ProjectionError
from passive_package_pilot import PROFILE, transform_site, view_path
from passive_route_compatibility import classify_routes
from publication_candidate import read_json, write_json
from test_passive_package_pilot import PassivePackageTests as Fixture


class PassiveRouteCompatibilityTests(unittest.TestCase):
    def fixture(self, scratch):
        site = scratch/"site"
        index, record, _ = Fixture().fixture(site)
        index["publication"]["complete_snapshots_api"] = False
        write_json(site, "data/index.json", index)
        original = {**index, "history_count": index["archive_history_count"],
                    "api": {"snapshots": "data/snapshots/<slug>/<date>-<hash>.json"}}
        transform_site(site, scratch, [record])
        inv = inventory(site, [record], PROFILE)
        report = index["reports"][0]
        source = report["html_path"]
        absent = "emails/synthetic/synthetic_01-01-2025.html"
        stale = "emails/synthetic/synthetic_02-01-2025.html"
        tracked = {source, record["source"], record["snapshot"], absent, "synthetic.html",
                   report["json_path"], report["series_path"], "old.html",
                   "data/snapshots/synthetic/old.json"}
        legacy = "".join(f'<a href="{p}">X</a>' for p in
                         (source, source, record["source"], absent, stale, "synthetic.html", "old.html"))
        return site, original, tracked, legacy, inv, record

    def test_classifies_routes_not_originals(self):
        with tempfile.TemporaryDirectory() as temp:
            site, original, tracked, legacy, inv, record = self.fixture(Path(temp))
            result = classify_routes(site, original, tracked, legacy, inv)
            self.assertTrue(result["ok"])
            self.assertEqual(result["legacy_catalog_unique_source_links"], 4)
            self.assertEqual(result["legacy_source_links_not_tracked"], 1)
            self.assertEqual(result["legacy_tracked_source_links_with_interstitial"], 2)
            self.assertEqual(result["legacy_tracked_source_links_absent"], 1)
            self.assertEqual(result["legacy_tracked_source_links_with_original_html"], 0)
            self.assertEqual(result["derived_view_routes_verified"], 2)
            self.assertEqual(result["tracked_snapshot_json_paths_present"], 1)
            self.assertEqual(result["tracked_snapshot_json_paths_absent"], 1)
            self.assertEqual(result["legacy_tracked_root_links_with_static_access_page"], 1)
            self.assertEqual(result["legacy_tracked_root_links_absent"], 1)
            self.assertFalse(result["original_custody_or_restoration_verified"])
            self.assertFalse(result["live_http_availability_verified"])

    def test_untracked_selected_and_tampered_view_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            site, original, tracked, legacy, inv, record = self.fixture(Path(temp))
            with self.assertRaisesRegex(ProjectionError, "unexpected_or_untracked_historical_route"):
                classify_routes(site, original, tracked-{record["source"]}, legacy, inv)
            view = site/view_path(record["source"])
            view.write_bytes(view.read_bytes()+b"changed")
            with self.assertRaisesRegex(ProjectionError, "route_representation_hash_mismatch"):
                classify_routes(site, original, tracked, legacy, inv)

    def test_missing_snapshot_and_restored_api_claim_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            site, original, tracked, legacy, inv, record = self.fixture(Path(temp))
            idx = read_json(site, "data/index.json")
            idx["api"]["snapshots"] = "data/snapshots/<slug>/<date>-<hash>.json"
            write_json(site, "data/index.json", idx)
            with self.assertRaisesRegex(ProjectionError, "unexpected_api_route_contract"):
                classify_routes(site, original, tracked, legacy, inv)
            del idx["api"]["snapshots"]
            write_json(site, "data/index.json", idx)
            (site/record["snapshot"]).unlink()
            with self.assertRaisesRegex(ProjectionError, "unexpected_or_untracked_historical_route"):
                classify_routes(site, original, tracked, legacy, inv)


if __name__ == "__main__":
    unittest.main()
