import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from publication_candidate import prepare_candidate, source_patterns, mask_html, catalog, redact_json

# Synthetic fixture only; never copies personal data from repository reports.
CPF = "529.982.247-25"
MASK = "***.982.247-**"


class PublicationCandidateTests(unittest.TestCase):
    def fixture(self, root):
        def put(path, value):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(value, dict):
                value = json.dumps(value, ensure_ascii=False)
            target.write_text(value, encoding="utf-8")
        slug = "teste"
        source = "emails/teste/teste_28-11-2026.html"
        raw = f"<html><table><tr><td>CPF {CPF}</td><td>1.234,56</td></tr></table></html>"
        digest = hashlib.sha256(raw.encode()).hexdigest()
        metadata = {"hash_conteudo": digest, "fonte_email_uid": "1234"}
        current = {"slug": slug, "date_iso": "2026-11-28", "title": "Teste", "date": "28/11/2026",
                   "html_path": source, "json_path": "data/reports/teste.json",
                   "series_path": "data/series/teste.json", "metadata": metadata}
        doc = {**current, "columns":["Obs", "Valor"], "rows":[{"Obs": CPF, "Valor": "1.234,56"}],
               "metrics":{"saldo":1234.56}, "totals":[{"values":{"Valor":1234.56}}], "row_types":[]}
        index = {"generated_at": "2026-11-28T08:00:00-03:00", "history_count": 8,
                 "api":{"snapshots":"data/snapshots/<slug>/<date>.json"}, "reports":[current]}
        put(source, raw)
        put("teste.html", raw)
        put("index.html", "<html><a href='dashboard.html'>Painel</a></html>")
        put("dashboard.html", "<html></html>")
        put("report-viewer.html", "<html></html>")
        put("relatorios.html", '<a href="emails/teste/old.html">Antigo</a>')
        put("assets/css/dashboard.css", "body{margin:0}")
        put("assets/js/dashboard.js", "'use strict';")
        put("data/index.json", index)
        put("data/reports/teste.json", doc)
        put("data/series/teste.json", {"slug": slug, "series":[{"date_iso":"2026-11-28","metrics":{"saldo":1234.56}}]})
        put("data/dashboard-summary.json", {"summary_version":"1","generated_at":index["generated_at"],
                                           "reports":{slug:doc}})
        put("data/search-index.json", {"documents":[{**current, "text":CPF}]})
        put("data/report-definitions.json", {"reports":{}})
        put("data/source-map.json", {source:"1234"})
        put("data/snapshots/teste/old.json", {"obs":CPF})
        put("emails/teste/old.html", CPF)
        return index, doc, source

    def test_current_candidate_preserves_financial_values_and_omits_legacy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            out = Path(temp) / "site"
            index, doc, source = self.fixture(root)
            self.assertEqual(source_patterns(root), ["/" + source])
            result = prepare_candidate(root, out)
            self.assertTrue(result["technical_gate_passed"])
            self.assertFalse(result["deployment_authorized"])
            self.assertEqual(result["report_count"], 1)
            self.assertEqual(result["html_files_with_masking"], 2)
            self.assertEqual(result["files_with_recognized_identifiers"], 0)
            published = json.loads((out/"data/reports/teste.json").read_text())
            self.assertEqual(published["metrics"], doc["metrics"])
            self.assertEqual(published["rows"][0], {"Obs": MASK,"Valor":"1.234,56"})
            self.assertIsNone(published["metadata"]["fonte_email_uid"])
            self.assertEqual(published["metadata"]["hash_conteudo"], doc["metadata"]["hash_conteudo"])
            self.assertEqual(published["publication_source"]["candidate_html_sha256"],
                             hashlib.sha256((out/source).read_bytes()).hexdigest())
            pindex = json.loads((out/"data/index.json").read_text())
            self.assertEqual(pindex["history_count"], 0)
            self.assertEqual(pindex["archive_history_count"], 8)
            self.assertNotIn("snapshots", pindex["api"])
            self.assertFalse((out/"data/source-map.json").exists())
            self.assertFalse((out/"data/snapshots").exists())
            self.assertFalse((out/"emails/teste/old.html").exists())
            self.assertIn("não estão incluídas", (out/"relatorios.html").read_text())
            self.assertIn(CPF, (root/source).read_text())
            self.assertNotIn(CPF, (out/source).read_text())

    def test_unsafe_path_and_source_hash_mismatch_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"repo"
            index, _, source = self.fixture(root)
            index["reports"][0]["html_path"] = "../secret.html"
            (root/"data/index.json").write_text(json.dumps(index))
            with self.assertRaises(ValueError):
                catalog(root)
            self.fixture(root)
            (root/source).write_text("changed")
            with self.assertRaisesRegex(ValueError, "does not match"):
                prepare_candidate(root, Path(temp)/"site")

    def test_encoded_residual_identifier_blocks_html(self):
        with self.assertRaisesRegex(ValueError, "Residual"):
            mask_html(("CPF &#53;" + CPF[1:]).encode())

    def test_uid_mask_keeps_numbers_elsewhere(self):
        self.assertEqual(redact_json({"saldo":0,"metadata":{"fonte_email_uid":5}}),
                         {"saldo":0,"metadata":{"fonte_email_uid":None}})

    def test_stage_cannot_overwrite_repo(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root)
            with self.assertRaises(ValueError):
                prepare_candidate(root, root/"site")


if __name__ == "__main__":
    unittest.main()
