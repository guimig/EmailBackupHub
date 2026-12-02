import datetime
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import data_generator
import email_processor
from privacy_audit import audit_tree
from privacy_redaction import identifier_counts, mask_personal_identifiers, redact_public_value, valid_cpf


# Constructed check-digit example; not taken from repository or e-mail contents.
CPF = "529.982.247-25"
MASK = "***.982.247-**"


class PrivacyRedactionTests(unittest.TestCase):
    def test_formatted_and_labeled_cpf_preserve_financial_values(self):
        self.assertTrue(valid_cpf(CPF))
        original = f"CPF {CPF}; CPF: 52998224725; NE 2026NE000123; R$ 1.234,56; 52998224725"
        masked = mask_personal_identifiers(original)
        self.assertEqual(masked, f"CPF {MASK}; CPF: {MASK}; NE 2026NE000123; R$ 1.234,56; 52998224725")
        self.assertEqual(identifier_counts(masked), {"formatted_cpf": 0, "labeled_cpf": 0, "labeled_siape": 0})
        self.assertEqual(mask_personal_identifiers(masked), masked)
        self.assertEqual(mask_personal_identifiers("111.111.111-11"), "111.111.111-11")
        self.assertEqual(mask_personal_identifiers("529.982.247-26"), "529.982.247-26")

    def test_siape_only_when_labeled(self):
        self.assertEqual(mask_personal_identifiers("SIAPE: 1234567 | conta 1234567"), "SIAPE: ****567 | conta 1234567")
        self.assertEqual(mask_personal_identifiers("SIAPE nº 12345678"), "SIAPE nº *****678")

    def test_html_and_plain_message_mask_before_storage(self):
        raw = f'<table><tr><td>CPF {CPF}</td><td>1.234,56</td></tr></table><script>evil()</script>'
        output = email_processor.sanitize_email_html(raw)
        self.assertNotIn(CPF, output)
        self.assertIn(MASK, output)
        self.assertIn("1.234,56", output)
        self.assertNotIn("<script", output)
        self.assertIn(MASK, email_processor.plain_text_to_html(f"<b>{CPF}</b>"))
        self.assertIn("&lt;b&gt;", email_processor.plain_text_to_html(f"<b>{CPF}</b>"))

    def test_generated_payload_preserves_money_rows_and_omits_uid(self):
        doc = {"rows":[{"obs":CPF,"valor":"12,34"}], "metrics":{"total":12.34},
               "metadata":{"fonte_email_uid":"123","hash_conteudo":"abc"}}
        result = redact_public_value(doc)
        self.assertEqual(result["rows"], [{"obs":MASK,"valor":"12,34"}])
        self.assertEqual(result["metrics"], doc["metrics"])
        self.assertIsNone(result["metadata"]["fonte_email_uid"])
        self.assertEqual(doc["rows"][0]["obs"], CPF)
        self.assertEqual(doc["metadata"]["fonte_email_uid"], "123")

    def test_source_uid_new_mapping_is_presence_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data" / "source-map.json"
            target.parent.mkdir()
            target.write_text(json.dumps({"emails/legacy.html":"123"}), encoding="utf-8")
            with patch.object(data_generator, "SOURCE_MAP_PATH", target), patch.object(data_generator, "REPO_ROOT", root):
                data_generator.record_source_uid(root / "emails" / "new.html", "999")
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"emails/legacy.html":"123", "emails/new.html":"[omitido]"})

    def test_audit_is_read_only_and_contains_no_original_identifiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "emails").mkdir()
            raw = f"<td>{CPF}</td><td>SIAPE: 1234567</td>"
            file = root / "emails" / "report.html"
            file.write_text(raw, encoding="utf-8")
            (root / "data" / "source-map.json").write_text('{"emails/report.html":"987654"}', encoding="utf-8")
            (root / "data" / "report.json").write_text(json.dumps({"metadata":{"fonte_email_uid":"987654"},"obs":CPF}), encoding="utf-8")
            result = audit_tree(root)
            self.assertEqual(result["scanned_files"], 3)
            self.assertEqual(result["occurrences"], {"formatted_cpf":2, "labeled_cpf":0, "labeled_siape":1, "source_uid":2})
            serialized = json.dumps(result)
            self.assertNotIn(CPF, serialized)
            self.assertNotIn("987654", serialized)
            self.assertNotIn("1234567", serialized)
            self.assertEqual(file.read_text(encoding="utf-8"), raw)


if __name__ == "__main__":
    unittest.main()
