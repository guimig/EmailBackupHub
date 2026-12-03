import json
from pathlib import Path
import tempfile
import unittest

from audit_exercise_series import audit


def ref(year, extracted=2026, status="indicated", evidence=None):
    return {"status": status, "year": year, "evidence_years": ([year] if year else []) if evidence is None else evidence,
            "report_date_year": extracted}


class ExerciseSeriesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data/series").mkdir(parents=True)

    def write(self, points, latest_ref, *, latest="2026-12-02", omitted=0, period="diaria"):
        series = {"slug": "test-report", "series_date_basis": "report_extraction", "series_min_date": "2026-01-01",
                  "omitted_before_min_date": omitted, "series": [{"date_iso": d, "exercise_reference": r, "totals": {"secret": 123}} for d, r in points]}
        index = {"history_count": len(points) + omitted, "reports": [{"slug": "test-report", "series_path": "data/series/test-report.json",
                 "date_iso": latest, "metadata": {"periodicidade": period, "exercise_reference": latest_ref}}]}
        for path, value in [("data/index.json", index), ("data/series/test-report.json", series)]:
            (self.root / path).write_text(json.dumps(value), encoding="utf-8")

    def test_partition_by_scope_and_no_financial_values(self):
        unknown = ref(None, status="unconfirmed")
        ambiguous = ref(None, status="ambiguous", evidence=[2025, 2026])
        self.write([("2026-01-01", ref(2025)), ("2026-02-01", unknown), ("2026-06-01", ambiguous),
                    ("2026-12-02", ref(2026))], ref(2026), omitted=9)
        result = audit(self.root)
        self.assertTrue(result["ok"])
        self.assertEqual(result["scope_counts"], {"2025": 1, "2026": 1, "unconfirmed": 1, "ambiguous": 1})
        self.assertTrue(result["reports"]["test-report"]["multiple_indicated_exercises"])
        self.assertNotIn("secret", json.dumps(result))

    def test_prior_exercise_is_warning_not_failure(self):
        for period, warning in [("diaria", True), ("historico", False)]:
            self.write([("2026-12-02", ref(2025))], ref(2025), period=period)
            result = audit(self.root)
            self.assertTrue(result["ok"])
            self.assertEqual(result["reports"]["test-report"]["recurring_prior_exercise"], warning)

    def test_empty_series_before_cutoff(self):
        self.write([], ref(None, extracted=2025, status="unconfirmed"), latest="2025-12-31", omitted=9)
        self.assertTrue(audit(self.root)["ok"])

    def test_invalid_evidence_and_extraction_order(self):
        self.write([("2026-06-01", ref(2026)), ("2026-02-01", ref(2025)),
                    ("2026-12-02", ref(2026, evidence=[2025]))], ref(2026))
        result = audit(self.root)
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"]["invalid_point"], 2)
        self.assertEqual(result["errors"]["latest_scope_not_in_series"], 1)

    def test_2027_rollover_keeps_previous_closure_and_new_opening_separate(self):
        unknown = ref(None, extracted=2027, status="unconfirmed")
        ambiguous = ref(None, extracted=2027, status="ambiguous", evidence=[2026, 2027])
        points = [("2026-12-31", ref(2026)), ("2027-01-02", ref(2026, extracted=2027)),
                  ("2027-01-03", unknown), ("2027-01-04", ambiguous),
                  ("2027-01-05", ref(2027, extracted=2027))]
        self.write(points, ref(2027, extracted=2027), latest="2027-01-05")
        result = audit(self.root)
        self.assertTrue(result["ok"])
        self.assertEqual(result["scope_counts"], {"2026": 2, "2027": 1, "unconfirmed": 1, "ambiguous": 1})
        report = result["reports"]["test-report"]
        self.assertEqual(report["groups"]["2026"]["last_extraction"], "2027-01-02")
        self.assertEqual(report["groups"]["2027"]["first_extraction"], "2027-01-05")
        self.assertFalse(report["recurring_prior_exercise"])

    def test_2027_same_day_distinct_positions_are_not_collapsed(self):
        previous = ref(2026, extracted=2027)
        current = ref(2027, extracted=2027)
        self.write([("2027-01-04", previous), ("2027-01-04", current)],
                   current, latest="2027-01-04")
        result = audit(self.root)
        self.assertTrue(result["ok"])
        self.assertEqual(result["published"], 2)
        self.assertEqual(result["scope_counts"], {"2026": 1, "2027": 1})

    def test_2027_extraction_year_and_catalog_scope_must_agree(self):
        self.write([("2027-01-04", ref(2026))], ref(2027, extracted=2027), latest="2027-01-04")
        result = audit(self.root)
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"]["invalid_point"], 1)
        self.assertEqual(result["errors"]["latest_scope_not_in_series"], 1)

    def test_unsafe_series_path_and_count_mismatch(self):
        self.write([("2026-12-02", ref(2026))], ref(2026))
        path = self.root / "data/index.json"
        data = json.loads(path.read_text())
        data["reports"][0]["series_path"] = "../foreign.json"
        path.write_text(json.dumps(data))
        result = audit(self.root)
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"]["invalid_series_or_catalog_reference"], 1)
        self.assertEqual(result["errors"]["history_count_mismatch"], 1)


if __name__ == "__main__":
    unittest.main()
