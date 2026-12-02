import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from publication_plan import ENTRY_PAGES, REQUIRED_DATA, estimate, local_path, links, read_tree


class PublicationPlanTests(unittest.TestCase):
    def test_local_paths_are_conservative(self):
        for value in ("https://example.org/a", "//host/a", "/root", "../a",
                      "data/%2e%2e/a", "data/%5ca", "data//a", "#fragment", "data/./a"):
            with self.subTest(value=value):
                self.assertIsNone(local_path(value))
        self.assertEqual(local_path("data/reports/a.json?version=1"), "data/reports/a.json")
        self.assertEqual(links('<a href="emails/a/x.html">x</a><script src="assets/a.js"></script>'),
                         {"emails/a/x.html", "assets/a.js"})

    def sample(self):
        files = {p: 10 for p in (*ENTRY_PAGES, *REQUIRED_DATA)}
        files.update({"assets/a.js": 20, "a.html": 30, "emails/a/latest.html": 40,
                      "emails/a/old.html": 100, "data/reports/a.json": 50,
                      "data/series/a.json": 60, "data/snapshots/a/old.json": 200,
                      "data/cache-index.json": 500, "main.py": 1000})
        index = {"api": {"snapshots": "data/snapshots/<slug>/<date>.json"}, "reports": [
            {"html_path": "emails/a/latest.html", "json_path": "data/reports/a.json",
             "series_path": "data/series/a.json",
             "viewer_path": "report-viewer.html?report=data/reports/a.json"}]}
        pages = {p: "" for p in ENTRY_PAGES}
        pages["relatorios.html"] = '<a href="emails/a/old.html">old</a><a href="a.html">latest</a>'
        pages["dashboard.html"] = '<script src="assets/a.js"></script>'
        return index, files, pages

    def test_profiles_keep_distinct_compatibility_costs(self):
        index, files, pages = self.sample()
        result = estimate(index, files, pages)
        profiles = result["profiles"]
        self.assertFalse(result["deployment_authorized"])
        self.assertTrue(result["snapshot_api_advertised"])
        self.assertEqual(result["missing_operational_paths"], 0)
        self.assertEqual(profiles["operational_candidate"]["bytes"], 280)
        self.assertEqual(profiles["operational_candidate"]["entry_links_not_in_profile"], 1)
        self.assertEqual(profiles["preserve_existing_catalog_links"]["bytes"], 380)
        self.assertEqual(profiles["preserve_existing_catalog_links"]["entry_links_not_in_profile"], 0)
        self.assertEqual(profiles["preserve_catalog_and_snapshot_api"]["bytes"], 580)
        self.assertEqual(profiles["preserve_catalog_and_snapshot_api"]["historical_snapshot_files"], 1)

    def test_missing_paths_and_invalid_reference_are_not_hidden(self):
        index, files, pages = self.sample()
        del files["data/reports/a.json"]
        index["reports"][0]["series_path"] = "../other.json"
        pages["relatorios.html"] += '<a href="missing.html">broken</a>'
        result = estimate(index, files, pages)
        self.assertEqual(result["missing_operational_paths"], 1)
        self.assertEqual(result["invalid_catalog_references"], 1)
        self.assertEqual(result["entry_page_missing_links"], 1)
        self.assertFalse(result["deployment_authorized"])

    def test_viewer_target_must_match_catalog(self):
        index, files, pages = self.sample()
        index["reports"][0]["viewer_path"] = "report-viewer.html?report=data/reports/b.json"
        self.assertEqual(estimate(index, files, pages)["invalid_catalog_references"], 1)

    def test_full_checkout_inventory_does_not_ask_git_for_blob_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "one.html").write_bytes(b"123")
            (root / "two.json").write_bytes(b"12")
            with patch("publication_plan.subprocess.check_output", return_value=b"one.html\x00two.json\x00") as command:
                self.assertEqual(read_tree(root), {"one.html": 3, "two.json": 2})
                command.assert_called_once_with(["git", "ls-files", "-z"], cwd=root)
            with patch("publication_plan.subprocess.check_output", return_value=b"missing.html\x00"):
                with self.assertRaisesRegex(RuntimeError, "Incomplete checkout"):
                    read_tree(root)

    def test_missing_entry_page_aborts(self):
        index, files, pages = self.sample()
        del pages["report-viewer.html"]
        with self.assertRaises(ValueError):
            estimate(index, files, pages)


if __name__ == "__main__":
    unittest.main()
