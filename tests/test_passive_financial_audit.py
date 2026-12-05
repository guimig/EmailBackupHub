import datetime
from pathlib import Path
import unittest

from bs4 import BeautifulSoup

from data_generator import pick_table
from passive_financial_audit import compare_source, financial_model


PATH = Path("emails/synthetic/synthetic_05-12-2026.html")
HEADER = ('<table><tr><td style="background-color:#ccc">Conta</td>'
          '<td style="background-color:#ccc">Valor R$</td></tr>'
          '<tr><td>A</td><td>10,50</td></tr>'
          '<tr><td>Total</td><td>10,50</td></tr></table>')


class PassiveFinancialAuditTests(unittest.TestCase):
    def test_detects_missing_header_evidence_without_mutating_parser(self):
        raw = HEADER.encode()
        result = compare_source(raw, "synthetic", PATH)
        self.assertTrue(result["grid_equal"])
        self.assertTrue(result["source_structural_header"])
        self.assertFalse(result["header_depth_equal"])
        self.assertTrue(result["with_original_header_depth_financial_fields_equal"])
        self.assertEqual(pick_table(BeautifulSoup(HEADER, "html.parser"), True)[1], 1)

    def test_detects_text_boundary_difference(self):
        raw = b"<table><tr><td>Conta</td><td>Valor</td></tr><tr><td>A<b>B</b></td><td>1,00</td></tr></table>"
        result = compare_source(raw, "synthetic", PATH)
        self.assertFalse(result["grid_equal"])

    def test_detects_date_evidence_difference(self):
        raw = ('<table><tr><td>Relat&oacute;rio gerado em: 04/12/2026</td></tr></table>'
               + HEADER).encode()
        # Date extraction uses literal source markup, not entity decoding.
        # Use a literal label to test the genuine provenance change.
        raw = raw.replace(b"Relat&oacute;rio", "Relatório".encode())
        result = compare_source(raw, "synthetic", PATH)
        self.assertTrue(result["equal_evidence_date"])
        self.assertTrue(result["equal_evidence_date_issue"])

    def test_equal_normalized_output_when_no_structure_lost(self):
        raw = b"<table><tr><td colspan=1>Relatorio de 2026</td></tr></table><table><tr><td>Conta</td><td>Valor</td></tr><tr><td>A</td><td>1,00</td></tr></table>"
        result = compare_source(raw, "synthetic", PATH)
        self.assertTrue(result["financial_fields_equal"])
        self.assertTrue(result["metric_values_equal"])
        self.assertTrue(result["financial_and_evidence_equal"])

    def test_model_comparison_includes_totals_and_raw_rows(self):
        a = financial_model("synthetic", [["Conta","Valor"],["A","1,00"],["Total","1,00"]], 1)
        b = financial_model("synthetic", [["Conta","Valor"],["A","2,00"],["Total","2,00"]], 1)
        self.assertNotEqual(a["rows"], b["rows"])
        self.assertNotEqual(a["totals"], b["totals"])
        self.assertNotEqual(a["row_types"], b["row_types"])


if __name__ == "__main__":
    unittest.main()
