import json
import unittest

import run_logger


class RunLoggerPrivacyTests(unittest.TestCase):
    def test_finish_run_masks_email_metadata_by_default(self):
        run_state = run_logger.start_run()
        result = run_logger.finish_run(
            run_state,
            {
                "emails_found": 1,
                "emails": [
                    {
                        "uid": "123",
                        "subject": "Relatorio financeiro sensivel",
                        "sender": "pessoa@example.com",
                        "slug": "relatorio-financeiro",
                        "email_date": "2026-07-12T08:00:00-03:00",
                        "html_path": "emails/relatorio/relatorio.html",
                        "status": "processed",
                    }
                ],
            },
            {"json_files": [f"data/reports/{idx}.json" for idx in range(60)]},
        )

        email = result["emails"][0]
        self.assertEqual(email["uid"], "[omitido]")
        self.assertEqual(email["subject"], "[mascarado]")
        self.assertEqual(email["sender"], "[mascarado]")
        self.assertEqual(email["slug"], "relatorio-financeiro")
        self.assertEqual(email["status"], "processed")
        self.assertEqual(result["generated_artifacts"]["json_files"][-1], {"truncated": 10})

    def test_finish_run_limits_email_entries(self):
        run_state = run_logger.start_run()
        emails = [{"status": "skipped", "reason": "nao_houve_retorno", "slug": f"r-{idx}"} for idx in range(105)]

        result = run_logger.finish_run(run_state, {"emails_found": 105, "emails": emails}, {})

        self.assertEqual(len(result["emails"]), 101)
        self.assertEqual(result["emails"][-1], {"truncated": 5})
        self.assertEqual(result["emails_skipped_no_return"], 105)

    def test_sanitize_run_record_masks_historical_entries(self):
        result = run_logger.sanitize_run_record(
            {
                "started_at": "2026-07-12T08:00:00-03:00",
                "emails": [
                    {
                        "uid": "999",
                        "subject": "Assunto antigo",
                        "sender": "antigo@example.com",
                        "slug": "relatorio",
                        "status": "processed",
                    }
                ],
                "generated_artifacts": {"json_files": [f"data/{idx}.json" for idx in range(55)]},
            }
        )

        self.assertEqual(result["emails"][0]["uid"], "[omitido]")
        self.assertEqual(result["emails"][0]["subject"], "[mascarado]")
        self.assertEqual(result["emails"][0]["sender"], "[mascarado]")
        self.assertEqual(result["generated_artifacts"]["json_files"][-1], {"truncated": 5})


    def test_old_exception_and_validation_text_not_republished(self):
        raw = "529.982.247-25 report@example.org"
        result = run_logger.sanitize_run_record({
            "emails":[{"uid":"1234","subject":raw,"sender":raw,"reason":raw,"status":"failed"}],
            "errors":[{"stage":"fetch","message":raw}],
            "generated_artifacts":{"validation":{"errors_count":1,"errors":[raw]},
                                   "retention":{"errors":[raw]}}
        })
        serialized = json.dumps(result)
        self.assertNotIn(raw, serialized)
        self.assertNotIn("report@example.org", serialized)
        self.assertNotIn("529.982.247-25", serialized)
        self.assertNotIn("1234", serialized)
        self.assertEqual(result["emails"][0]["reason"], "falha_detalhe_restrito")
        self.assertEqual(result["errors"][0]["message"], "Error")
        self.assertEqual(result["generated_artifacts"]["validation"]["errors_count"],1)

    def test_new_error_keeps_only_class_and_stage(self):
        state=run_logger.start_run()
        run_logger.add_run_error(state,"fetch",ValueError("secret text"))
        self.assertEqual(state["errors"],[{"stage":"fetch","message":"ValueError"}])

    def test_storage_outcomes_are_allowlisted(self):
        for value in ("created", "identical", "replaced_same_filename"):
            detail = run_logger.safe_email_entry({"status": "processed", "storage_outcome": value})
            self.assertEqual(detail["storage_outcome"], value)
        for item in ({"status": "processed", "storage_outcome": "private@example.org"},
                     {"status": "failed", "storage_outcome": "created"}):
            self.assertNotIn("storage_outcome", run_logger.safe_email_entry(item))


if __name__ == "__main__":
    unittest.main()
