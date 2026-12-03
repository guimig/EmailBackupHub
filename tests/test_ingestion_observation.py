import json
import unittest

from ingestion_observation import build_ingestion_observation


class IngestionObservationTests(unittest.TestCase):
    def test_counts_outcomes_and_preserves_mixed_report_observations(self):
        result = build_ingestion_observation([
            {"slug": "provisionamentos", "status": "processed"},
            {"slug": "provisionamentos", "status": "skipped", "reason": "nao_houve_retorno"},
            {"slug": "provisionamentos", "status": "failed"},
            {"slug": "restos-a-pagar-rap", "status": "skipped", "reason": "other"},
            {"slug": "restos-a-pagar-rap", "status": "unexpected"},
        ], {"provisionamentos", "restos-a-pagar-rap"})
        self.assertEqual(result["counts"], {
            "processed": 1, "no_return": 1, "skipped_other": 1,
            "failed": 1, "unclassified": 1,
        })
        self.assertEqual(result["reports"]["provisionamentos"]["no_return"], 1)
        self.assertEqual(result["reports"]["provisionamentos"]["failed"], 1)
        self.assertEqual(sum(result["unknown_report"].values()), 0)

    def test_unknown_report_and_raw_metadata_are_not_emitted(self):
        secret = "unregistered-private-value@example.org"
        result = build_ingestion_observation([
            {"slug": secret, "status": "skipped", "reason": "nao_houve_retorno",
             "uid": "849201", "subject": secret, "sender": secret, "email_date": secret},
            {"slug": "provisionamentos", "status": "failed", "reason": secret,
             "html_path": secret, "mailbox_uidvalidity": 837701},
        ], {"provisionamentos"})
        serialized = json.dumps(result)
        for value in (secret, "849201", "837701", "mailbox_uidvalidity", "html_path"):
            self.assertNotIn(value, serialized)
        self.assertEqual(result["unknown_report"]["no_return"], 1)
        self.assertEqual(result["reports"]["provisionamentos"]["failed"], 1)

    def test_empty_successful_ingestion_is_explicit(self):
        result = build_ingestion_observation([], {"provisionamentos"})
        self.assertEqual(result["scope"], "ingestion_observation")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(sum(result["counts"].values()), 0)
        self.assertEqual(result["reports"], {})

    def test_malformed_details_count_without_disclosing_values(self):
        result = build_ingestion_observation([None, {"slug": [], "status": "failed"},
                                               {"slug": "known", "status": {"raw": 1}}], {"known"})
        self.assertEqual(result["counts"]["unclassified"], 2)
        self.assertEqual(result["unknown_report"]["failed"], 1)
        self.assertEqual(result["reports"]["known"]["unclassified"], 1)

    def test_large_batch_is_bounded_by_configured_reports(self):
        details = [{"slug": str(i), "status": "processed"} for i in range(1000)]
        details += [{"slug": "known", "status": "skipped", "reason": "nao_houve_retorno"}] * 500
        result = build_ingestion_observation(details, {"known"})
        self.assertEqual(set(result["reports"]), {"known"})
        self.assertEqual(result["unknown_report"]["processed"], 1000)
        self.assertEqual(result["counts"]["no_return"], 500)
        for outcome, total in result["counts"].items():
            self.assertEqual(total, result["unknown_report"][outcome] +
                             sum(report[outcome] for report in result["reports"].values()))

    def test_storage_counts_only_processed_and_whitelisted_outcomes(self):
        observations = [
            {"status": "processed", "storage_outcome": "created"},
            {"status": "processed", "storage_outcome": "identical"},
            {"status": "processed", "storage_outcome": "replaced_same_filename"},
            {"status": "processed", "storage_outcome": "private@example.org"},
            {"status": "failed", "storage_outcome": "created"},
        ]
        result = build_ingestion_observation(observations, set())
        self.assertEqual(result["storage_counts"], {
            "created": 1, "identical": 1, "replaced_same_filename": 1, "unclassified": 1,
        })
        self.assertNotIn("private@example.org", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
