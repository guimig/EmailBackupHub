import contextlib
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from dashboard_summary import compact_series
from data_generator import build_series
from series_horizon_pilot import PilotError, core_projection, main, project


class HorizonPilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.slug = "test-report"
        self.cache, self.retained, self.docs = {}, [], []
        self.target = dt.date(2024, 1, 1)

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def snapshot(self, date, title, columns, *, write=True):
        tag = hashlib.sha256((date + title).encode()).hexdigest()
        rel = f"data/snapshots/{self.slug}/{date}-{tag[:12]}.json"
        source = f"emails/{self.slug}/{tag[:12]}.html"
        doc = {"slug": self.slug, "date_iso": date, "date": dt.date.fromisoformat(date).strftime("%d/%m/%Y"),
               "title": title, "columns": columns, "metadata": {"hash_conteudo": tag},
               "totals": [{"label": "private-fixture", "values": {"amount": 123.45}}]}
        self.cache[source] = {"slug": self.slug, "date_iso": date, "snapshot_path": rel}
        self.retained.append({"path": source, "date_iso": date})
        self.docs.append(doc)
        if write:
            self.write(rel, doc)
        return doc, rel

    def inputs(self):
        published = build_series(self.slug, self.docs, dt.date(2026, 1, 1))
        # Treat the existing published financial position as immutable in the pilot.
        for point in published["series"]:
            point["metrics"]["existing_value"] = 12.34
        latest = published["series"][-1]
        self.write("data/index.json", {"generated_at": "version", "history_count": len(self.retained),
                   "reports": [{"slug": self.slug, "series_path": f"data/series/{self.slug}.json",
                                "date_iso": latest["date_iso"],
                                "metadata": {"exercise_reference": latest["exercise_reference"]}}]})
        self.write("data/retention-plan.json", {"summary": {"retained_files": len(self.retained)},
                   "reports": [{"slug": self.slug, "retained_files": len(self.retained), "retained": self.retained}]})
        self.write("data/cache-index.json", self.cache)
        self.write(f"data/series/{self.slug}.json", published)
        self.write("data/dashboard-summary.json", {"generated_at": "version", "reports": {
                   self.slug: {"series_data": compact_series(published), "metrics": {"current": 12.34}}}})
        return published

    def tree_hashes(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob("*") if p.is_file()}

    def test_expands_only_omitted_positions_without_writing(self):
        self.snapshot("2025-12-31", "Saldo", ["014/2025"])
        self.snapshot("2025-12-30", "Saldo", [])
        self.snapshot("2026-01-01", "Saldo", ["JAN/2026"], write=False)
        self.inputs()
        before = self.tree_hashes()
        result = project(self.root, self.target)
        self.assertTrue(result["ok"])
        self.assertEqual(result["existing_positions_preserved"], 1)
        self.assertEqual(result["additional_positions"], 2)
        self.assertEqual(result["additional_scope_counts"], {"2025": 1, "unconfirmed": 1})
        self.assertGreater(result["summary_bytes_delta"], 0)
        self.assertGreater(result["series_bytes_delta"], 0)
        self.assertEqual(before, self.tree_hashes())
        self.assertNotIn("private-fixture", json.dumps(result))
        self.assertNotIn("existing_value", json.dumps(result))

    def test_2027_closure_and_opening_do_not_become_same_exercise(self):
        self.snapshot("2025-12-31", "Saldo", ["013/2025"])
        self.snapshot("2027-01-02", "Saldo", ["014/2026"], write=False)
        self.snapshot("2027-01-03", "Saldo", ["000/2027"], write=False)
        self.snapshot("2027-01-04", "Saldo", ["JAN/2026", "JAN/2027"], write=False)
        self.snapshot("2027-01-05", "Saldo", [], write=False)
        published = self.inputs()
        self.assertEqual([p["exercise_reference"]["status"] for p in published["series"]],
                         ["indicated", "indicated", "ambiguous", "unconfirmed"])
        self.assertEqual([p["exercise_reference"]["year"] for p in published["series"]],
                         [2026, 2027, None, None])
        result = project(self.root, self.target)
        self.assertEqual(result["existing_positions_preserved"], 4)
        self.assertEqual(result["additional_scope_counts"], {"2025": 1})

    def test_unchanged_cutoff_and_partial_horizon(self):
        self.snapshot("2025-12-31", "Saldo", ["014/2025"], write=False)
        self.snapshot("2026-01-02", "Saldo", [], write=False)
        self.inputs()
        result = project(self.root, dt.date(2026, 1, 1))
        self.assertEqual(result["additional_positions"], 0)
        self.assertEqual(result["still_excluded"], 1)
        self.assertEqual(result["summary_bytes_delta"], 0)
        self.assertEqual(result["series_bytes_delta"], 0)

    def test_missing_omitted_snapshot_fails_without_disclosing_path(self):
        self.snapshot("2025-12-31", "Saldo", [], write=False)
        self.snapshot("2026-01-02", "Saldo", [], write=False)
        self.inputs()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root)]), 1)
        self.assertEqual(json.loads(out.getvalue())["error"], "invalid_or_unreadable_input")
        self.assertNotIn("snapshots/", out.getvalue())

    def test_published_identity_mismatch_fails(self):
        self.snapshot("2026-01-02", "Saldo", [], write=False)
        published = self.inputs()
        published["series"][0]["hash_conteudo"] = "a" * 64
        self.write(f"data/series/{self.slug}.json", published)
        self.write("data/dashboard-summary.json", {"generated_at": "version", "reports": {
                   self.slug: {"series_data": compact_series(published)}}})
        with self.assertRaisesRegex(PilotError, "published_selection_mismatch"):
            project(self.root, self.target)

    def test_core_projection_preserves_current_and_extends_only_rap_history(self):
        import copy
        slugs = ["restos-a-pagar-rap", "provisionamentos"]
        current = {"date_iso": "2026-12-02", "hash_conteudo": "a" * 64,
                   "metrics": {"amount": 123.45}}
        historical = {"date_iso": "2025-12-31", "hash_conteudo": "b" * 64,
                      "metrics": {"amount": 99.99}}
        index = {"schema_version": "1.6", "generated_at": "v", "reports": [
            {"slug": slug, "date_iso": current["date_iso"],
             "metadata": {"hash_conteudo": current["hash_conteudo"]}} for slug in slugs]}
        summary = {"schema_version": "1.6", "summary_version": "1", "generated_at": "v",
                   "reports": {slug: {"slug": slug, "date_iso": current["date_iso"],
                                      "metadata": {"hash_conteudo": current["hash_conteudo"]},
                                      "metrics": {"amount": 123.45}, "series_data": {"series": [current]}}
                               for slug in slugs}}
        projected = copy.deepcopy(summary)
        for doc in projected["reports"].values():
            doc["series_data"]["series"].insert(0, historical)
        before, after = core_projection(index, summary, projected)
        self.assertEqual(before["reports"]["provisionamentos"], after["reports"]["provisionamentos"])
        self.assertEqual(after["reports"]["restos-a-pagar-rap"]["series_data"]["series"], [historical, current])
        self.assertEqual(summary["reports"]["restos-a-pagar-rap"]["series_data"]["series"], [current])
        projected["reports"]["provisionamentos"]["metrics"]["amount"] = 0
        with self.assertRaisesRegex(PilotError, "current_core_report_changed"):
            core_projection(index, summary, projected)

    def test_summary_mismatch_and_target_after_cutoff_fail(self):
        self.snapshot("2026-01-02", "Saldo", [], write=False)
        self.inputs()
        with self.assertRaisesRegex(PilotError, "target_after_published_cutoff"):
            project(self.root, dt.date(2027, 1, 1))
        self.write("data/dashboard-summary.json", {"generated_at": "wrong", "reports": {}})
        with self.assertRaisesRegex(PilotError, "summary_catalog_mismatch"):
            project(self.root, self.target)


if __name__ == "__main__":
    unittest.main()
