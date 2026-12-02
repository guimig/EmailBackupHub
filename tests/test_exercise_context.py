import datetime as dt
import unittest

from exercise_context import exercise_reference, exercise_fields, series_start_date
from data_generator import build_series
from dashboard_summary import compact_report


class ExerciseContextTests(unittest.TestCase):
    def test_prior_year_period_columns_override_extraction_year(self):
        fields = exercise_fields("Crédito disponível", dt.date(2027, 1, 3),
                                ["Saldo / 013/2026", "Saldo / 014/2026"])
        self.assertEqual(fields["exercicio"], 2026)
        self.assertEqual(fields["exercise_reference"]["year"], 2026)
        self.assertEqual(fields["exercise_reference"]["report_date_year"], 2027)
        self.assertEqual(fields["exercise_reference"]["source"], "column_periods")

    def test_title_and_opening_balance_are_evidence_but_conflict_is_not_silently_resolved(self):
        fields = exercise_fields("Despesas - 2026", dt.date(2027, 1, 3), ["000/2026 / Saldo"])
        self.assertEqual(fields["exercise_reference"]["source"], "title_and_column_periods")
        conflict = exercise_fields("Despesas - 2026", dt.date(2027, 1, 3), ["JAN/2027 / Saldo"])
        self.assertEqual(conflict["exercise_reference"]["status"], "ambiguous")
        self.assertIsNone(conflict["exercicio"])

    def test_extraction_year_is_explicitly_unconfirmed_without_evidence(self):
        fields = exercise_fields("Restos a Pagar", dt.date(2027, 1, 3), ["NE CCor", "Saldo"])
        self.assertEqual(fields["exercicio"], 2027)
        self.assertIsNone(fields["exercise_reference"]["year"])
        self.assertEqual(fields["exercise_reference"]["status"], "unconfirmed")
        self.assertEqual(exercise_reference("Despesas 2024 e 2025", dt.date(2027,1,3))["status"], "ambiguous")

    def test_history_horizon_is_configurable_and_does_not_admit_pre_2024(self):
        self.assertEqual(series_start_date("2024-01-01"), dt.date(2024,1,1))
        self.assertEqual(series_start_date("2027-01-01"), dt.date(2027,1,1))
        for raw in ["2023-12-31", "2026-02-30", "invalid"]:
            with self.assertRaises(ValueError):
                series_start_date(raw)

    def test_series_labels_exercise_without_mixing_or_deleting_snapshots(self):
        def snapshot(date, title, columns):
            return {"date": date, "date_iso": date, "title": title, "slug":"sample",
                    "metadata":{"hash_conteudo":"test"}, "columns":columns,"rows":[],"totals":[]}
        docs = [snapshot("2025-12-31","Sample 2025",[]),
                snapshot("2027-01-03","Sample",["013/2026 / Saldo"]),
                snapshot("2027-01-04","Sample",["JAN/2027 / Saldo"])]
        series = build_series("sample", docs, dt.date(2024,1,1))
        self.assertEqual(series["series_date_basis"],"report_extraction")
        self.assertEqual([row["exercicio"] for row in series["series"]],[2025,2026,2027])
        self.assertEqual(len(docs),3)
        summary = compact_report({"metadata":{"hash_conteudo":"h","exercicio":2026,
                    "exercise_reference":{"year":2026,"status":"indicated"},"private":"omit"}}, series)
        self.assertEqual(summary["metadata"]["exercise_reference"]["year"],2026)
        self.assertNotIn("private",summary["metadata"])
        self.assertEqual(summary["series_data"]["series"][1]["exercise_reference"]["year"],2026)


if __name__ == "__main__":
    unittest.main()
