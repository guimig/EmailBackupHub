"""Read-only financial reconciliation for explicitly supported report metrics.

Does not change published metrics or infer accounting equivalence from unrelated
balances. Monetary arithmetic is exact in cents. Differences are diagnostics,
not grounds to block ingestion of otherwise structurally valid reports.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

EXPENSE = "despesas-empenhadas-liquidadas-e-pagas-mes-lancamento"
BALANCE = "saldos-de-empenhos-do-exercicio-conta-contabil"

# Explicit descriptive markers: no positional Valor N fallback or generic
# "last column" assumptions. Ambiguity is reported, not silently resolved.
RULES = {
    "credito-disponivel-mes-lancamento": {
        "credito_disponivel": ("saldo r conta contabil", "credito disponivel"),
    },
    "provisionamentos": {"provisionado": ("saldo moeda origem item informacao",)},
    "recolhimento-proprio-gru": {"gru_arrecadada": ("724210100 arrecadacao liquida por cod de recolhimento",)},
    "restos-a-pagar-rap": {
        "rap_pago": ("restos a pagar pagos proc e n proc",),
        "rap_a_pagar": ("restos a pagar a pagar proc e n proc",),
    },
    EXPENSE: {
        "empenhado": ("despesas empenhadas controle empenho",),
        "liquidado": ("despesas liquidadas controle empenho",),
        "pago": ("despesas pagas controle empenho",),
    },
    BALANCE: {
        "saldo_a_liquidar": ("622920101 empenhos a liquidar",),
        "liquidado_a_pagar": ("622920103 empenhos liquidados a pagar",),
        "pago": ("622920104 empenhos pagos",),
    },
}
MONEY = re.compile(r"[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?")
NE_FIELDS = ("NE CCor", "Natureza Despesa", "Natureza Despesa Detalhada")


def normalized(value):
    s = unicodedata.normalize("NFKD", str(value or ""))
    return re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in s.lower() if not unicodedata.combining(ch))).strip()


def money_cents(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        if isinstance(value, (int, float, Decimal)):
            amount = Decimal(str(value))
        elif isinstance(value, str):
            text = value.strip().replace("\u00a0", " ").strip()
            negative = text.startswith("(") and text.endswith(")")
            if negative:
                text = text[1:-1].strip()
            text = re.sub(r"^R\$\s*", "", text, flags=re.I)
            if not MONEY.fullmatch(text):
                return None
            amount = Decimal(text.replace(".", "").replace(",", "."))
            if negative:
                if amount < 0:
                    return None
                amount = -amount
        else:
            return None
        if not amount.is_finite():
            return None
        cents = amount * 100
        return int(cents) if cents == cents.to_integral_value() else None
    except (InvalidOperation, ValueError, OverflowError):
        return None


def unique_column(columns, markers):
    matches = [column for column in columns if isinstance(column, str)
               and any(marker in normalized(column) for marker in markers)]
    return matches[0] if len(matches) == 1 else None


def unique_grand_total(doc):
    candidates = [item for item in doc.get("totals") or [] if isinstance(item, dict)
                  and normalized(item.get("label")) in {"total", "total geral"}]
    return candidates[0] if len(candidates) == 1 else None


def audit_metric(doc, metric, markers):
    column = unique_column(doc.get("columns") or [], markers)
    total = unique_grand_total(doc)
    base = {"metric": metric, "column": column, "status": "indisponivel",
            "detail_cents": None, "source_total_cents": None, "published_cents": None,
            "numeric_rows": 0, "blank_rows": 0, "invalid_rows": 0}
    if column is None:
        return {**base, "reason": "coluna descritiva ausente ou ambigua"}
    if total is None:
        return {**base, "reason": "total geral ausente ou ambiguo"}
    source_total = money_cents((total.get("values") or {}).get(column))
    published = money_cents((doc.get("metrics") or {}).get(metric))
    metadata = (doc.get("metrics_meta") or {}).get(metric) or {}
    values = []
    for row in doc.get("rows") or []:
        value = row.get(column) if isinstance(row, dict) else None
        if value is None or (isinstance(value, str) and value.strip() in {"", "-", "—"}):
            base["blank_rows"] += 1
            continue
        cents = money_cents(value)
        if cents is None:
            base["invalid_rows"] += 1
        else:
            values.append(cents)
    base.update(numeric_rows=len(values), detail_cents=sum(values) if values else None,
                source_total_cents=source_total, published_cents=published)
    if source_total is None or published is None or not values:
        return {**base, "reason": "valor monetario ou detalhe indisponivel"}
    if base["invalid_rows"]:
        return {**base, "status": "parcial", "reason": "detalhes nao numericos"}
    if (metadata.get("status") != "ok" or metadata.get("fallback") is True
            or not (metadata.get("source") or metadata.get("method"))):
        return {**base, "status": "parcial", "reason": "origem da metrica nao confirmada"}
    if base["detail_cents"] != source_total or published != source_total:
        return {**base, "status": "divergente", "reason": "detalhes, total geral e metrica publicada nao coincidem"}
    return {**base, "status": "conciliado", "reason": "detalhes, total geral e metrica publicada coincidem"}


def exercise_evidence(doc):
    metadata = doc.get("metadata")
    if not isinstance(metadata, dict):
        return {"status": "unconfirmed", "year": None}
    reference = metadata.get("exercise_reference")
    if not isinstance(reference, dict):
        return {"status": "unconfirmed", "year": None}
    status, year = reference.get("status"), reference.get("year")
    if status == "ambiguous":
        return {"status": "ambiguous", "year": None}
    if status != "indicated":
        return {"status": "unconfirmed", "year": None}
    if (type(year) is not int or not 2000 <= year <= 2099
            or reference.get("evidence_years") != [year]
            or reference.get("source") not in {"title", "column_periods", "title_and_column_periods"}
            or metadata.get("exercicio") != year):
        return {"status": "inconsistent", "year": None}
    return {"status": "indicated", "year": year}


def audit_report(doc):
    slug = doc.get("slug")
    return {"slug": slug, "report_date": doc.get("date_iso"),
            "exercise_reported": (doc.get("metadata") or {}).get("exercicio"),
            "exercise_evidence": exercise_evidence(doc),
            "metrics": {metric: audit_metric(doc, metric, markers)
                        for metric, markers in RULES.get(slug, {}).items()}}


def coverage_keys(doc):
    rows = doc.get("rows") or []
    keys = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        values = tuple(str(row.get(field) or "").strip() for field in NE_FIELDS)
        if not all(values):
            return None
        keys.append(values)
    if not keys or len(set(keys)) != len(keys):
        return None
    return set(keys)


def compare_expense_balances(expense, balance):
    result = {"status": "indisponivel", "reason": "", "comparisons": []}
    if not expense or not balance:
        return {**result, "reason": "relatorio ausente"}
    date = expense.get("date_iso")
    evidence = {"expense": exercise_evidence(expense), "balance": exercise_evidence(balance)}
    result["exercise_evidence"] = evidence
    if not date or date != balance.get("date_iso"):
        return {**result, "reason": "datas de relatorio nao equivalentes"}
    result["report_date"] = date
    a, b = coverage_keys(expense), coverage_keys(balance)
    if a is None or b is None or a != b:
        return {**result, "reason": "cobertura de chaves NE/ND/ND detalhada nao demonstrada"}
    result["coverage_count"] = len(a)
    year = evidence["expense"]["year"]
    if not year or year != evidence["balance"]["year"]:
        return {**result, "reason": "exercicio indicado equivalente nao demonstrado; ano de extracao nao basta"}
    e, s = audit_report(expense)["metrics"], audit_report(balance)["metrics"]
    if not all(item["status"] == "conciliado" for item in [*e.values(), *s.values()]):
        return {**result, "reason": "uma ou mais metricas de base nao conciliadas"}
    committed, liquidated, paid = (e[key]["published_cents"] for key in ("empenhado", "liquidado", "pago"))
    pairs = (
        ("pago", paid, s["pago"]["published_cents"]),
        ("liquidado_a_pagar", liquidated - paid, s["liquidado_a_pagar"]["published_cents"]),
        ("saldo_a_liquidar", committed - liquidated, s["saldo_a_liquidar"]["published_cents"]),
    )
    comparisons = [{"metric": name, "expected_cents": expected, "observed_cents": observed,
                    "difference_cents": observed - expected} for name, expected, observed in pairs]
    return {**result, "status": "conciliado" if all(item["difference_cents"] == 0 for item in comparisons) else "divergente",
            "reason": "mesma data de relatorio, exercicio indicado e cobertura unica de NE/ND/ND detalhada; nao equivale a certificacao contabil",
            "coverage_count": len(a), "report_date": date, "exercise_reported": year,
            "comparisons": comparisons}


def audit_repository(reports_dir):
    reports = {}
    missing = []
    for slug in RULES:
        path = Path(reports_dir) / (slug + ".json")
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or doc.get("slug") != slug:
                raise ValueError("slug or document shape invalid")
            reports[slug] = doc
        except (OSError, ValueError, json.JSONDecodeError):
            missing.append(slug)
    audits = [audit_report(doc) for doc in reports.values()]
    summary = {status: 0 for status in ("conciliado", "divergente", "parcial", "indisponivel")}
    for report in audits:
        for item in report["metrics"].values():
            summary[item["status"]] += 1
    return {"scope": "explicitly_supported_current_report_metrics", "missing_reports": missing,
            "summary": summary, "reports": audits,
            "cross_report": compare_expense_balances(reports.get(EXPENSE), reports.get(BALANCE))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", type=Path, default=Path(__file__).resolve().parent / "data" / "reports")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_repository(args.reports_dir)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
