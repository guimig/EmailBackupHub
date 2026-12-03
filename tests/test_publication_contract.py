import json
import tempfile
import unittest
from pathlib import Path

from dashboard_summary import compact_report
from publication_contract import audit_publication, safe_artifact_path


class PublicationContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.slug = "fixture"
        self.html = "emails/fixture/fixture_02-12-2026.html"
        self.h = "a" * 64
        self.item = {"slug": self.slug, "date_iso": "2026-12-02",
                     "metadata": {"hash_conteudo": self.h}, "html_path": self.html,
                     "json_path": "data/reports/fixture.json", "series_path": "data/series/fixture.json",
                     "viewer_path": "report-viewer.html?report=data/reports/fixture.json"}
        self.doc = {**self.item, "columns": ["Valor"], "rows": [{"Valor": "1,00"}],
                    "metrics": {"valor": 1}, "totals": []}
        self.series = {"schema_version": "1.6", "slug": self.slug, "series_date_basis": "report_extraction",
                       "series_min_date": "2026-01-01", "series": [{"date_iso": self.item["date_iso"],
                                    "hash_conteudo": self.h, "metrics": {"valor": 1}}]}
        self.write(self.html, "<table></table>", raw=True)
        self.write_all()

    def write(self, relative, content, raw=False):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if raw else json.dumps(content), encoding="utf-8")

    def write_all(self):
        self.write("data/index.json", {"schema_version": "1.6", "generated_at": "v1", "reports": [self.item]})
        self.write(self.item["json_path"], self.doc)
        self.write(self.item["series_path"], self.series)
        self.write("data/dashboard-summary.json", {"schema_version":"1.6", "summary_version":"1",
                   "generated_at":"v1", "reports":{self.slug:compact_report(self.doc, self.series)}})
        self.write("data/search-index.json", {"schema_version":"1.6","generated_at":"older",
                   "documents":[dict(self.item)]})

    def codes(self, source=True):
        return [x["code"] for x in audit_publication(self.root, check_source_files=source)["errors"]]

    def test_consistent_publication_accepts_independent_search_timestamp(self):
        self.assertEqual(self.codes(), [])

    def test_rejects_mismatched_report_summary_series_and_search(self):
        self.write("data/reports/fixture.json", {**self.doc, "metadata":{"hash_conteudo":"b"*64}})
        self.write("data/series/fixture.json", {**self.series, "series":[]})
        self.write("data/search-index.json", {"schema_version":"1.6","documents":[{**self.item,"date_iso":"2026-11-30"}]})
        self.assertTrue({"report_identity_mismatch","current_position_missing_from_series",
                         "summary_content_mismatch","search_identity_mismatch"}.issubset(self.codes()))

    def test_versioned_search_rejects_same_date_different_hash_and_missing_version(self):
        index = json.loads((self.root / "data/index.json").read_text())
        index["search_version"] = "1"
        self.write("data/index.json", index)
        self.assertIn("search_version_mismatch", self.codes())
        document = {**self.item, "hash_conteudo": self.h, "text": "fixture"}
        search = {"schema_version": "1.6", "search_version": "1", "documents": [document]}
        self.write("data/search-index.json", search)
        self.assertEqual(self.codes(), [])
        document["hash_conteudo"] = "b" * 64
        self.write("data/search-index.json", search)
        self.assertIn("search_source_revision_mismatch", self.codes())
        document["hash_conteudo"] = self.h
        document["text"] = None
        self.write("data/search-index.json", search)
        self.assertIn("search_source_revision_mismatch", self.codes())

    def test_before_horizon_does_not_require_a_series_point(self):
        self.item["date_iso"] = self.doc["date_iso"] = "2025-12-31"
        self.series["series"] = []
        self.write_all()
        self.assertEqual(self.codes(), [])

    def test_duplicates_and_noncanonical_paths_fail_without_echoing_input(self):
        bad = {**self.item, "json_path":"../../private.json"}
        self.write("data/index.json", {"schema_version":"1.6","generated_at":"v1","reports":[bad, self.item]})
        result = audit_publication(self.root)
        self.assertIn("catalog_duplicate_or_invalid_slug", self.codes())
        self.assertIn("noncanonical_data_path", self.codes())
        self.assertNotIn("private.json", json.dumps(result))

    def test_source_file_required_only_in_full_checkout(self):
        (self.root / self.html).unlink()
        self.assertIn("source_path_invalid_or_missing", self.codes())
        self.assertEqual(self.codes(source=False), [])

    def test_symlinks_and_encoded_paths_rejected(self):
        (self.root / "link").symlink_to(self.root / "data", target_is_directory=True)
        for path in ("link/index.json", "../outside", "data/%2e%2e/x", "https://external/x", "data//x", "data\\x"):
            self.assertIsNone(safe_artifact_path(self.root, path))


if __name__ == "__main__":
    unittest.main()
