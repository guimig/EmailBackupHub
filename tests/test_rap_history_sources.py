import datetime as dt
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from audit_rap_history_sources import SLUG, audit, available, candidate_counts, compare_point, select
from data_generator import full_report_document, series_item


class RapHistorySourceTests(unittest.TestCase):
    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
        else:
            path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.date = "2025-12-31"
        self.source = f"emails/{SLUG}/{SLUG}_31-12-2025.html"
        self.raw = b"<html><table><tr><th>Natureza Despesa</th><th>Valor 11</th><th>Valor 12</th></tr><tr><td>private-fixture</td><td>1000,00</td><td>2000,00</td></tr></table></html>"
        source_path = self.write(self.source, self.raw)
        self.digest = hashlib.sha256(self.raw).hexdigest()
        doc = full_report_document(source_path, {}, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))
        doc["html_path"] = self.source
        self.snapshot = f"data/snapshots/{SLUG}/{self.date}-{self.digest[:12]}.json"
        self.write(self.snapshot, doc)
        self.write("data/retention-plan.json", {"reports": [{"slug": SLUG, "retained_files": 1,
                   "retained": [{"path": self.source, "date_iso": self.date}]}]})
        self.write("data/cache-index.json", {self.source: {"slug": SLUG, "date_iso": self.date,
                   "content_hash": self.digest, "snapshot_path": self.snapshot}})
        self.write(f"data/series/{SLUG}.json", {"slug": SLUG, "series_min_date": "2026-01-01",
                   "omitted_before_min_date": 1, "series": []})

    def test_real_parser_replay_no_writes_and_no_raw_values(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        total, targets = select(self.root)
        self.assertEqual((total, len(targets)), (1, 1))
        result = audit(self.root)
        self.assertTrue(result["ok"])
        self.assertEqual(result["counts"]["verified_sources"], 1)
        self.assertEqual(result["counts"]["replay_without_totals"], 1)
        self.assertEqual(result["positions"][0]["newly_available"], 0)
        self.assertNotIn("private-fixture", json.dumps(result))
        self.assertNotIn(self.digest, json.dumps(result))
        self.assertNotIn(self.source, json.dumps(result))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_source_revision_mismatch_blocks_replay(self):
        self.write(self.source, self.raw + b"changed")
        with self.assertRaisesRegex(ValueError, "source_revision_mismatch"):
            audit(self.root)

    def test_candidate_counts_distinguish_absence_from_low_quality_without_amounts(self):
        totals = {"totals": [{"label": "Total", "values": {"RAP Pago": 10.25, "RAP a Pagar": 0}}]}
        result = candidate_counts(totals)
        self.assertEqual(result["rap_pago"], {"eligible_numeric_candidates": 1,
                         "accepted_quality_candidates": 0, "rejected_low_candidates": 1})
        self.assertEqual(result["rap_a_pagar"]["accepted_quality_candidates"], 1)
        self.assertNotIn("10.25", json.dumps(result))
        self.assertEqual(candidate_counts({"totals": []})["rap_pago"]["eligible_numeric_candidates"], 0)

    def test_metrics_require_provenance_and_keep_zero(self):
        before = {"metrics": {"rap_pago": 0}, "metrics_meta": {"rap_pago": {"status": "ok", "source": "totals"}}}
        after = {"metrics": {"rap_pago": 0, "rap_a_pagar": 123},
                 "metrics_meta": {"rap_pago": {"status": "ok", "source": "totals"},
                                  "rap_a_pagar": {"status": "ok", "source": "totals"}}}
        self.assertTrue(available(before, "rap_pago"))
        self.assertFalse(available(before, "rap_a_pagar"))
        self.assertEqual(compare_point(before, after)["newly_available"], 1)
        self.assertEqual(compare_point(before, after)["existing_values_changed"], 0)
        after["metrics_meta"]["rap_a_pagar"].pop("source")
        self.assertEqual(compare_point(before, after)["newly_available"], 0)


if __name__ == "__main__":
    unittest.main()
