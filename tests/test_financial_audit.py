import json
import tempfile
import unittest
from pathlib import Path

from financial_audit import (BALANCE, EXPENSE, RULES, audit_metric, audit_report,
                             audit_repository, compare_expense_balances, money_cents)

CREDIT = "credito-disponivel-mes-lancamento"
CREDIT_COL = "Saldo - R$ (Conta Contábil) / NOV/2026"
EXP_COLS = ["29 / DESPESAS EMPENHADAS (CONTROLE EMPENHO)",
            "31 / DESPESAS LIQUIDADAS (CONTROLE EMPENHO)",
            "34 / DESPESAS PAGAS (CONTROLE EMPENHO)"]
BAL_COLS = ["622920101 / = EMPENHOS A LIQUIDAR", "622920103 / = EMPENHOS LIQUIDADOS A PAGAR",
            "622920104 / = EMPENHOS PAGOS"]


def make_doc(slug, columns, values, metrics):
    row = {"NE CCor": "TESTE-NE", "Natureza Despesa": "339000",
           "Natureza Despesa Detalhada": "339030"}
    row.update(dict(zip(columns, values)))
    total = {col: money_cents(value) / 100 for col, value in zip(columns, values)}
    return {"slug": slug, "date_iso": "2026-11-28", "metadata": {"exercicio": 2026, "exercise_reference": {
                "status": "indicated", "year": 2026, "source": "title", "evidence_years": [2026]}},
            "columns": columns, "rows": [row], "totals": [{"label": "Total", "values": total}],
            "metrics": metrics,
            "metrics_meta": {key: {"status": "ok", "source": "totals", "fallback": False} for key in metrics}}


class FinancialAuditTests(unittest.TestCase):
    def test_exact_money_and_missing_are_distinct(self):
        for raw, expected in [("R$ 1.234,56", 123456), ("(R$ 0,01)", -1),
                              ("0,00", 0), ("1.234", 123400), (0, 0), (0.29, 29)]:
            self.assertEqual(money_cents(raw), expected)
        for raw in [None, True, "", "—", "2026NE000001", "12/03/2026",
                    float("nan"), float("inf"), 0.001, "12,345"]:
            self.assertIsNone(money_cents(raw))

    def test_conciliation_keeps_blanks_distinct_from_zero(self):
        doc = make_doc(CREDIT, [CREDIT_COL], ["0,00"], {"credito_disponivel": 0})
        doc["rows"].append({CREDIT_COL: ""})
        result = audit_report(doc)["metrics"]["credito_disponivel"]
        self.assertEqual(result["status"], "conciliado")
        self.assertEqual(result["blank_rows"], 1)
        self.assertEqual(result["detail_cents"], 0)
        doc["rows"][0][CREDIT_COL] = ""
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "indisponivel")

    def test_no_silent_positional_or_multiple_period_fallback(self):
        doc = make_doc(CREDIT, [CREDIT_COL], ["10,00"], {"credito_disponivel": 10})
        doc["columns"].append("Saldo - R$ (Conta Contábil) / DEZ/2026")
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "indisponivel")
        doc["columns"] = ["Valor 11"]
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "indisponivel")

    def test_one_cent_divergence_and_ambiguous_total_are_detected(self):
        doc = make_doc(CREDIT, [CREDIT_COL], ["10,00"], {"credito_disponivel": 10.01})
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "divergente")
        doc["totals"].append(doc["totals"][0])
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "indisponivel")

    def test_invalid_details_and_unconfirmed_provenance_are_partial(self):
        doc = make_doc(CREDIT, [CREDIT_COL], ["10,00"], {"credito_disponivel": 10})
        doc["rows"].append({CREDIT_COL: "sem dado"})
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "parcial")
        doc["rows"].pop()
        doc["metrics_meta"]["credito_disponivel"]["fallback"] = True
        self.assertEqual(audit_report(doc)["metrics"]["credito_disponivel"]["status"], "parcial")

    def test_cross_report_compares_only_same_date_year_and_unique_keys(self):
        e = make_doc(EXPENSE, EXP_COLS, ["100,00", "70,00", "50,00"],
                     {"empenhado": 100, "liquidado": 70, "pago": 50})
        b = make_doc(BALANCE, BAL_COLS, ["30,00", "20,00", "50,00"],
                     {"saldo_a_liquidar": 30, "liquidado_a_pagar": 20, "pago": 50})
        self.assertEqual(compare_expense_balances(e, b)["status"], "conciliado")
        b["date_iso"] = "2026-11-29"
        self.assertEqual(compare_expense_balances(e, b)["status"], "indisponivel")
        b["date_iso"] = e["date_iso"]
        b["rows"][0]["NE CCor"] = "OUTRA-NE"
        self.assertEqual(compare_expense_balances(e, b)["status"], "indisponivel")
        b["rows"][0]["NE CCor"] = "TESTE-NE"
        b["rows"].append(dict(b["rows"][0]))
        self.assertEqual(compare_expense_balances(e, b)["status"], "indisponivel")

    def test_cross_report_detects_same_scope_divergence_without_altering_reports(self):
        e = make_doc(EXPENSE, EXP_COLS, ["100,00", "70,00", "50,00"],
                     {"empenhado": 100, "liquidado": 70, "pago": 50})
        b = make_doc(BALANCE, BAL_COLS, ["30,01", "20,00", "50,00"],
                     {"saldo_a_liquidar": 30.01, "liquidado_a_pagar": 20, "pago": 50})
        before = json.dumps(b)
        result = compare_expense_balances(e, b)
        self.assertEqual(result["status"], "divergente")
        self.assertEqual(result["comparisons"][-1]["difference_cents"], 1)
        self.assertEqual(json.dumps(b), before)

    def test_extraction_year_only_never_establishes_cross_report_exercise(self):
        e = make_doc(EXPENSE, EXP_COLS, ["100,00", "70,00", "50,00"],
                     {"empenhado": 100, "liquidado": 70, "pago": 50})
        b = make_doc(BALANCE, BAL_COLS, ["30,00", "20,00", "50,00"],
                     {"saldo_a_liquidar": 30, "liquidado_a_pagar": 20, "pago": 50})
        for status, reference in (
            ("unconfirmed", None),
            ("unconfirmed", {"status": "unconfirmed", "year": None}),
            ("ambiguous", {"status": "ambiguous", "year": None, "evidence_years": [2025, 2026]}),
            ("inconsistent", {"status": "indicated", "year": 2026, "source": "title", "evidence_years": [2025]}),
            ("inconsistent", {"status": "indicated", "year": 2025, "source": "title", "evidence_years": [2025]}),
        ):
            with self.subTest(status=status, reference=reference):
                b["metadata"]["exercise_reference"] = reference
                result = compare_expense_balances(e, b)
                self.assertEqual(result["status"], "indisponivel")
                self.assertEqual(result["coverage_count"], 1)
                self.assertEqual(result["comparisons"], [])
                self.assertEqual(result["exercise_evidence"]["balance"]["status"], status)
                self.assertEqual(audit_report(b)["metrics"]["pago"]["status"], "conciliado")
        b["metadata"] = {"exercicio": 2025, "exercise_reference": {
            "status": "indicated", "year": 2025, "source": "title", "evidence_years": [2025]}}
        self.assertEqual(compare_expense_balances(e, b)["status"], "indisponivel")


    def test_read_only_repository_inventory_missing_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / (CREDIT + ".json")
            raw = json.dumps(make_doc(CREDIT, [CREDIT_COL], ["1,00"], {"credito_disponivel": 1}))
            file.write_text(raw, encoding="utf-8")
            result = audit_repository(root)
            self.assertEqual(result["summary"]["conciliado"], 1)
            self.assertEqual(len(result["missing_reports"]), len(RULES) - 1)
            self.assertEqual(file.read_text(encoding="utf-8"), raw)


if __name__ == "__main__":
    unittest.main()
