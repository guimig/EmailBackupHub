import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest

from audit_history_coverage import AuditInputError, audit_history, main


class HistoryCoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.retained = []
        self.cache = {}
        self.before = dt.date(2026, 1, 1)

    def write(self, path, value):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path.stat().st_size

    def snapshot(self, date, tag, title, columns, write=True, **extra):
        slug = "report"
        source = f"emails/{slug}/{tag}.html"
        prefix = tag * 12
        path = f"data/snapshots/{slug}/{date}-{prefix}.json"
        self.retained.append({"path": source, "date_iso": date, "reasons": ["monthly_close"]})
        self.cache[source] = {"slug": slug, "date_iso": date, "snapshot_path": path}
        return self.write(path, {"slug": slug, "date_iso": date, "title": title, "columns": columns,
                                 "metadata": {"hash_conteudo": prefix + "0" * 52}, **extra}) if write else 0

    def inputs(self):
        self.write("data/index.json", {"history_count": len(self.retained), "reports": [{"slug": "report"}]})
        self.write("data/retention-plan.json", {"summary": {"retained_files": len(self.retained)},
                   "reports": [{"slug": "report", "retained_files": len(self.retained), "retained": self.retained}]})
        self.write("data/cache-index.json", self.cache)

    def test_selected_subset_and_exercise_evidence(self):
        sizes = [self.snapshot("2025-12-29", "a", "Saldo", ["013/2025", "014/2025"], rows=["do-not-output"]),
                 self.snapshot("2025-12-30", "b", "Despesas", ["Saldo"]),
                 self.snapshot("2025-12-31", "c", "Despesas 2025", ["JAN/2026"])]
        self.snapshot("2026-01-01", "d", "Atual", [], write=False)
        self.cache["unselected"] = {"date_iso": "2025-01-01"}
        self.inputs()
        r = audit_history(self.root, self.before)
        self.assertTrue(r["ok"])
        self.assertEqual(r["selected_count"], 4)
        self.assertEqual(r["unique_snapshot_paths"], 4)
        self.assertEqual(r["cache_unselected"], 1)
        self.assertEqual(r["selected_by_extraction_year"], {"2025": 3, "2026": 1})
        h = r["historical"]
        self.assertEqual(h["selected"], 3)
        self.assertEqual(h["audited"], 3)
        self.assertEqual(h["raw_snapshot_bytes"], sum(sizes))
        self.assertEqual(h["exercise_states"], {"indicated": 1, "unconfirmed": 1, "ambiguous": 1})
        self.assertEqual(h["indicated_years"], {"2025": 1})
        self.assertEqual(h["with_special_period_headers"], 1)
        self.assertEqual(h["without_stored_exercise_reference"], 3)
        self.assertNotIn("do-not-output", json.dumps(r))

    def test_bad_paths_and_missing_or_mismatched_data_are_not_success(self):
        self.snapshot("2025-12-29", "a", "Saldo", [])
        self.snapshot("2025-12-30", "b", "Saldo", [], write=False)
        self.snapshot("2025-12-31", "c", "Saldo", [], metadata={"hash_conteudo": "wrong"})
        self.cache[self.retained[0]["path"]]["snapshot_path"] = "../../private.json"
        self.retained.append(dict(self.retained[0]))
        self.inputs()
        r = audit_history(self.root, self.before)
        self.assertFalse(r["ok"])
        self.assertEqual(r["historical"]["audited"], 0)
        self.assertEqual(r["errors"], {"invalid_snapshot_path": 1, "unreadable_historical_snapshot": 1,
                                       "snapshot_identity_mismatch": 1, "duplicate_selected_path": 1})
        self.assertNotIn("private.json", json.dumps(r))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--root", str(self.root)]), 1)

    def test_missing_inputs_or_invalid_threshold(self):
        with self.assertRaises(AuditInputError):
            audit_history(self.root, self.before)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root), "--before", "20260230"]), 2)
        self.assertEqual(json.loads(out.getvalue()), {"ok": False, "errors": {"invalid_input": 1}})

    def test_all_selected_includes_current_and_detects_missing_files(self):
        self.snapshot("2025-12-31", "a", "Saldo", [])
        self.snapshot("2026-12-02", "b", "Saldo", ["013/2025"])
        self.snapshot("2027-01-02", "c", "Saldo", [], write=False)
        self.inputs()
        result = audit_history(self.root, None)
        self.assertEqual(result["scope"], "all_selected")
        self.assertIsNone(result["before_extraction_date"])
        self.assertEqual(result["historical"]["selected"], 3)
        self.assertEqual(result["historical"]["audited"], 2)
        self.assertEqual(result["errors"], {"unreadable_historical_snapshot": 1})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root), "--all-selected"]), 1)
        self.assertEqual(json.loads(out.getvalue())["scope"], "all_selected")

    def test_snapshot_symlink_is_rejected(self):
        self.snapshot("2025-12-31", "a", "Saldo", [])
        path = self.root / next(iter(self.cache.values()))["snapshot_path"]
        alternate = self.root / "alternate.json"
        path.rename(alternate)
        path.symlink_to(alternate)
        self.inputs()
        r = audit_history(self.root, self.before)
        self.assertEqual(r["errors"], {"invalid_snapshot_path": 1})
        self.assertEqual(r["historical"]["audited"], 0)


if __name__ == "__main__":
    unittest.main()
