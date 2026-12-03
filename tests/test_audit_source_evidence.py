import datetime as dt
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from audit_source_evidence import HEADER_BYTES, analyze, audit
from exercise_context import exercise_reference


def published(title, columns=(), date="2026-12-02"):
    return {"title": title, "date_iso": date, "metadata": {
            "exercise_reference": exercise_reference(title, dt.date.fromisoformat(date), columns)}}


class SourceEvidenceTests(unittest.TestCase):
    def test_markup_date_candidate_is_not_raw_regex_match(self):
        raw = "<html><title>Relatório</title><body>Relat&oacute;rio gerado em: <b>02/12/2026</b></body></html>".encode()
        result = analyze(raw, published("Relatório"), [])
        self.assertEqual(result["raw_label"]["status"], "not_found")
        self.assertEqual(result["visible_prefix_label"]["status"], "matches_published_date")

    def test_title_override_is_distinguished_from_source_title(self):
        raw = b'<table><td colspan="1">Relatorio sem ano</td></table>'
        result = analyze(raw, published("Relatório 2025"), [])
        self.assertEqual(result["source_title_years"], [])
        self.assertEqual(result["display_title_years"], [2025])
        self.assertEqual(result["published_exercise_scope"], "2025")
        self.assertEqual(result["scope_using_source_title_and_published_columns"], "unconfirmed")
        self.assertTrue(result["scope_differs_without_display_title"])

    def test_2027_extraction_does_not_override_special_period(self):
        columns = ["014/2026"]
        raw = b'<title>Relatorio</title>'
        result = analyze(raw, published("Relatório", columns, "2027-01-03"), columns)
        self.assertEqual(result["scope_using_source_title_and_published_columns"], "2026")
        self.assertFalse(result["scope_differs_without_display_title"])

    def test_multiple_invalid_and_truncated_candidates_are_explicit(self):
        raw = ("Relatorio gerado em: 02/12/2026 Relatorio gerado em: 01/12/2026 " +
               " " * HEADER_BYTES + "Relatorio gerado em: 31/02/2026").encode()
        result = analyze(raw, published("Relatório"), [])
        self.assertEqual(result["raw_label"]["status"], "invalid_candidate")
        self.assertEqual(result["visible_prefix_label"]["status"], "multiple_candidates")
        self.assertTrue(result["prefix_truncated"])

    def test_audit_verifies_hash_and_outputs_no_source_text(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            slug = "provisionamentos"
            path = f"emails/{slug}/{slug}_02-12-2026.html"
            raw = b'<title>private-fixture</title><body>Relatorio gerado em: 02/12/2026</body>'
            source = root / path
            source.parent.mkdir(parents=True)
            source.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            item = {**published("Provisionamentos"), "slug": slug, "html_path": path,
                    "json_path": f"data/reports/{slug}.json", "series_path": f"data/series/{slug}.json"}
            item["metadata"]["hash_conteudo"] = digest
            (root / "data").mkdir()
            (root / "data/index.json").write_text(json.dumps({"generated_at": "v", "reports": [item]}))
            (root / "data/dashboard-summary.json").write_text(json.dumps({"generated_at": "v", "reports": {
                slug: {"date_iso": item["date_iso"], "metadata": {"hash_conteudo": digest}, "columns": []}}}))
            result = audit(root)
            self.assertTrue(result["ok"])
            self.assertEqual(result["counts"]["verified_sources"], 1)
            self.assertNotIn("private-fixture", json.dumps(result))
            self.assertNotIn(digest, json.dumps(result))
            self.assertNotIn(path, json.dumps(result))
            source.write_bytes(raw + b"changed")
            self.assertEqual(audit(root)["errors"], {"source_hash_mismatch": 1})


if __name__ == "__main__":
    unittest.main()
