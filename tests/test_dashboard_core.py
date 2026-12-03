import copy
import json
from pathlib import Path
import tempfile
import unittest

from dashboard_summary import CORE_SLUGS, build_dashboard_core
from publication_io import write_json


class DashboardCoreTests(unittest.TestCase):
    def fixture(self):
        slugs = [*CORE_SLUGS, "other-report"]
        points = [
            {"date_iso": "2026-01-01", "hash_conteudo": "old", "metrics": {"value": 12.34}},
            {"date_iso": "2026-12-02", "hash_conteudo": "old", "metrics": {"value": 23.45}},
            {"date_iso": "2026-12-02", "hash_conteudo": "current", "metrics": {"value": 34.56}},
        ]
        reports = {slug: {"slug": slug, "date_iso": "2026-12-02", "metadata": {"hash_conteudo": "current"},
                          "metrics": {"value": 34.56}, "metrics_meta": {"value": {"status": "ok"}},
                          "totals": [{"values": {"value": 34.56}}], "row_types": [{"type": "total"}],
                          "column_schema": [{"name": "value"}], "series_data": {"series": copy.deepcopy(points)}}
                   for slug in slugs}
        index = {"schema_version": "1.6", "generated_at": "v", "reports": [
            {"slug": slug, "date_iso": doc["date_iso"], "metadata": doc["metadata"]} for slug, doc in reports.items()]}
        summary = {"schema_version": "1.6", "summary_version": "1", "generated_at": "v", "reports": reports}
        return index, summary

    def test_projection_preserves_current_positions_and_all_rap_history(self):
        index, summary = self.fixture()
        original = copy.deepcopy(summary)
        core = build_dashboard_core(index, summary)
        self.assertEqual(set(core["reports"]), set(CORE_SLUGS))
        self.assertEqual(core["generated_at"], "v")
        self.assertEqual(core["core_version"], "1")
        for slug, doc in core["reports"].items():
            before = summary["reports"][slug]
            self.assertEqual({k: v for k, v in doc.items() if k != "series_data"},
                             {k: v for k, v in before.items() if k != "series_data"})
            self.assertEqual(doc["series_data"]["series"], before["series_data"]["series"] if slug == "restos-a-pagar-rap" else before["series_data"]["series"][-1:])
        self.assertEqual(summary, original)

    def test_missing_report_is_not_created_and_no_match_stays_empty(self):
        index, summary = self.fixture()
        missing = CORE_SLUGS[0]
        index["reports"] = [r for r in index["reports"] if r["slug"] != missing]
        del summary["reports"][missing]
        current = CORE_SLUGS[1]
        summary["reports"][current]["series_data"]["series"].pop()
        core = build_dashboard_core(index, summary)
        self.assertNotIn(missing, core["reports"])
        self.assertEqual(core["reports"][current]["series_data"]["series"], [])

    def test_inconsistent_version_identity_and_coverage_rejected(self):
        for change in ("version", "hash", "coverage", "series"):
            index, summary = self.fixture()
            doc = summary["reports"][CORE_SLUGS[0]]
            if change == "version":
                summary["generated_at"] = "old"
            elif change == "hash":
                doc["metadata"]["hash_conteudo"] = "different"
                # Fixture shares metadata with the index; separate the reference.
                index["reports"][0]["metadata"] = {"hash_conteudo": "current"}
            elif change == "coverage":
                del summary["reports"][CORE_SLUGS[0]]
            else:
                doc["series_data"]["series"] = [None]
            with self.assertRaises(ValueError):
                build_dashboard_core(index, summary)

    def test_minified_json_preserves_cents_and_noop_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "core.json"
            data = {"value": 12.34, "label": "posição"}
            self.assertTrue(write_json(path, data, compact=True))
            self.assertEqual(json.loads(path.read_text()), data)
            self.assertNotIn("\n", path.read_text())
            self.assertFalse(write_json(path, data, compact=True))


if __name__ == "__main__":
    unittest.main()
