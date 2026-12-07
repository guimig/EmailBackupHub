"""Disposable historical catalogs. No publishing, persistent copies or deploy.

Materialize verified masked pairs only in a temporary test tree. The public
repository and source checkout are not modified. Never execute source HTML.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import tempfile
from urllib.parse import parse_qs, quote, urlsplit

from dashboard_summary import build_dashboard_core
from historical_publication_pilot import (
    EXPLORATORY_PROFILES, FULL_RETENTION_PROFILE, MEASUREMENT_PROFILES, PROFILES,
    RECENT_PROFILE, RECENT_WINDOW_DAYS, WEEKLY_PROFILE, ProjectionError, civil, measure_pair,
    in_recent_window, profile_includes, report_dates, require, selected_records, strict_path,
)
from privacy_audit import audit_tree
from privacy_redaction import identifier_counts
from publication_candidate import (
    ACCESS_CSP, BUDGET, browser_audit, catalog, package_footprint, prepare_access_variant,
    prepare_candidate, read_json, stage_file_hashes, write_bytes, write_json,
)

PROFILE_LABELS = {"monthly": "Seleção mensal provisória",
                  "monthly_and_year_boundaries": "Seleção mensal e transições de exercício",
                  WEEKLY_PROFILE: "Seleção mensal, transições de exercício e semanal",
                  FULL_RETENTION_PROFILE: "Todas as posições do plano de retenção",
                  RECENT_PROFILE: f"Seleção mensal, transições, semanal e janela recente de {RECENT_WINDOW_DAYS} dias"}
REASON_LABELS = {"monthly_close": "Seleção mensal provisória",
                 "year_end_provisional": "Encerramento provisório",
                 "year_open_provisional": "Abertura provisória"}


def viewer_link(relative):
    return "report-viewer.html?report=" + quote(relative, safe="")


def current_links(report):
    return [(viewer_link(report["json_path"]), "Visualizar"),
            (report["html_path"], "HTML"), (report["json_path"], "JSON"),
            (report["series_path"], "Série")]


def history_links(row):
    return [(viewer_link(row["snapshot"]), "Visualizar versão"),
            (row["source"], "HTML"), (row["snapshot"], "JSON")]


def anchors(links):
    return " ".join(f'<a href="{html.escape(path, quote=True)}">{html.escape(label)}</a>'
                    for path, label in links)


def exercise_label(reference):
    if reference["status"] == "indicated":
        year = reference["year"]
        require(type(year) is int and 2000 <= year <= 2099, "invalid_exercise_evidence")
        return f"Exercício indicado: {year}"
    if reference["status"] == "ambiguous":
        return "Exercício ambíguo"
    require(reference["status"] == "unconfirmed", "invalid_exercise_evidence")
    return "Exercício não confirmado"


def historical_catalog_html(index, profile, rows):
    selected = len(rows)
    archive = index["archive_history_count"]
    require(type(archive) is int and archive >= selected > 0, "invalid_catalog_coverage")
    grouped = {}
    for row in rows:
        grouped.setdefault(row["slug"], []).append(row)
    current, groups = [], []
    current_dates = report_dates(index)
    for report in index["reports"]:
        slug = report["slug"]
        title = html.escape(str(report.get("title") or slug))
        iso = civil(report["date_iso"])
        current.append(f'<li data-current-row="1"><strong>{title}</strong> '
                       f'<time datetime="{iso.isoformat()}">{iso.strftime("%d/%m/%Y")}</time>'
                       f'<nav aria-label="Acessos ao relatório atual">{anchors(current_links(report))}</nav></li>')
        entries = grouped.get(slug, [])
        if not entries:
            continue
        versions = []
        for row in sorted(entries, key=lambda x: x["date_iso"], reverse=True):
            day = civil(row["date_iso"])
            labels = [label for reason, label in REASON_LABELS.items() if reason in row["reasons"]]
            if profile in EXPLORATORY_PROFILES and "weekly" in row["reasons"]:
                labels.append("Seleção semanal provisória")
            if profile in (FULL_RETENTION_PROFILE, RECENT_PROFILE):
                if "recent_daily" in row["reasons"]:
                    if profile == FULL_RETENTION_PROFILE:
                        labels.append("Seleção diária recente")
                    elif in_recent_window(row, current_dates):
                        labels.append("Seleção diária na janela experimental")
                if "latest" in row["reasons"]:
                    labels.append("Última versão selecionada")
                elif profile == RECENT_PROFILE and row["current"]:
                    labels.append("Versão atual incluída")
            require(bool(labels), "missing_historical_selection_reason")
            if row["current"]:
                labels.append("Também disponível como atual")
            versions.append(f'<li data-history-row="1"><time datetime="{day.isoformat()}">'
                            f'{day.strftime("%d/%m/%Y")}</time> · '
                            f'{html.escape(" / ".join(labels))}<p>{html.escape(exercise_label(row["exercise"]))}</p>'
                            f'<nav aria-label="Acessos à versão selecionada">{anchors(history_links(row))}</nav></li>')
        groups.append(f'<details><summary>{title} ({len(entries)})</summary><ul>'
                      + "\n".join(versions) + "</ul></details>")
    return f"""<!doctype html>
<html lang="pt-BR" data-pilot-historical-catalog="1">
<head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{ACCESS_CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Relatórios — catálogo histórico seletivo</title>
<style>
:root {{font-family:system-ui,sans-serif;color-scheme:light dark;line-height:1.55}}
body {{margin:0}}
main {{max-width:68rem;margin:1rem auto;padding:1rem;overflow-wrap:anywhere}}
h1 {{font-size:clamp(1.5rem,4vw,2rem)}}
ul {{list-style:none;padding:0;margin:0}}
li {{padding:.8rem 0;border-bottom:1px solid currentColor}}
li p {{margin:.25rem 0}}
nav {{display:flex;flex-wrap:wrap;gap:.5rem 1rem}}
a {{display:inline-block;padding:.3rem 0;text-underline-offset:.2em}}
a:focus-visible,summary:focus-visible {{outline:2px solid currentColor;outline-offset:3px}}
details {{margin:.6rem 0;padding:.65rem;border:1px solid currentColor;border-radius:.4rem}}
summary {{cursor:pointer;font-weight:600}}
</style></head>
<body><main>
<h1>Relatórios disponíveis — piloto histórico</h1>
<nav aria-label="Navegação">{anchors([("dashboard.html", "Painel financeiro"), ("index.html", "Início")])}</nav>
<p role="status">{PROFILE_LABELS[profile]}. Versão temporária de homologação; não autorizada para publicação.</p>
<p>Versões individuais neste perfil: <strong id="catalogSelected">{selected}</strong>.
Posições selecionadas no plano de retenção: <strong id="catalogRetained">{archive}</strong>.
Posições desse plano sem versão individual neste perfil: <strong id="catalogOmitted">{archive-selected}</strong>.</p>
<p>O plano não representa todo o acervo. A ausência nesta página não significa exclusão.
As datas informadas são de referência da extração; seleção mensal ou de transição não comprova fechamento contábil.
O exercício é apresentado apenas quando indicado pela evidência do relatório.
As séries consolidadas permanecem no horizonte atual. Não há API histórica completa.</p>
<section aria-labelledby="currentTitle"><h2 id="currentTitle">Relatórios atuais</h2>
<ul>{"".join(current)}</ul></section>
<section aria-labelledby="historyTitle"><h2 id="historyTitle">Versões individuais selecionadas</h2>
{"".join(groups)}</section>
</main></body></html>
""".encode("utf-8")


class CatalogInspection(HTMLParser):
    TAGS = {"html", "head", "meta", "title", "style", "body", "main", "h1", "h2", "nav",
            "a", "p", "strong", "section", "ul", "li", "time", "details", "summary"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = Counter()
        self.csp = []
        self.current = self.history = 0
        self.invalid = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if (tag not in self.TAGS or len(values) != len(attrs)
                or any(k.startswith("on") or k in ("src", "srcdoc", "action", "target", "download", "style")
                       for k in values) or ("href" in values and tag != "a")):
            self.invalid = True
        if tag == "meta" and "http-equiv" in values:
            if values["http-equiv"].lower() != "content-security-policy":
                self.invalid = True
            else:
                self.csp.append(values.get("content"))
        if tag == "a":
            self.links[values.get("href")] += 1
        if tag == "li":
            self.current += values.get("data-current-row") == "1"
            self.history += values.get("data-history-row") == "1"


def verify_catalog(site, index, rows, payload):
    parser = CatalogInspection()
    parser.feed(payload.decode("utf-8"))
    parser.close()
    expected = Counter(["dashboard.html", "index.html"])
    for report in index["reports"]:
        expected.update(path for path, _ in current_links(report))
    for row in rows:
        expected.update(path for path, _ in history_links(row))
    require(not parser.invalid and parser.links == expected and parser.csp == [ACCESS_CSP]
            and parser.current == len(index["reports"]) and parser.history == len(rows),
            "catalog_markup_or_link_mismatch")
    for href in expected:
        url = urlsplit(href)
        require(not url.scheme and not url.netloc and not url.fragment
                and strict_path(site, url.path).is_file(), "catalog_destination_missing")
        if url.query:
            targets = parse_qs(url.query, strict_parsing=True)
            require(url.path == "report-viewer.html" and set(targets) == {"report"}
                    and len(targets["report"]) == 1
                    and strict_path(site, targets["report"][0]).is_file(), "catalog_viewer_destination_missing")
    require(not any(identifier_counts(html.unescape(payload.decode("utf-8"))).values()),
            "catalog_residual_identifier")
    return sum(expected.values())


def stage_profile(root, baseline, site, records, profile, *, check_browser=False,
                  allow_oversize_measurement=False):
    root, baseline, site = (Path(x).resolve() for x in (root, baseline, site))
    require(all(a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
                for a, b in ((root, baseline), (root, site), (baseline, site)))
            and not site.exists(), "stage_not_isolated")
    require(profile in MEASUREMENT_PROFILES, "unknown_historical_profile")
    require(not allow_oversize_measurement or profile in EXPLORATORY_PROFILES, "oversize_measurement_not_allowed")
    index = catalog(baseline)
    marker = index.get("publication") or {}
    require(marker.get("profile") == "operational_candidate" and marker.get("deployment_authorized") is False
            and index.get("history_count") == 0 and "snapshots" not in index.get("api", {}),
            "invalid_operational_baseline")
    before = stage_file_hashes(baseline)
    expected = dict(before)
    baseline_bytes = sum(strict_path(baseline, p).stat().st_size for p in before)
    shutil.copytree(baseline, site)
    current_dates = report_dates(index)
    chosen = [r for r in records if profile_includes(profile, r, current_dates=current_dates)]
    require(bool(chosen), "empty_historical_profile")
    if profile == FULL_RETENTION_PROFILE:
        require(len(chosen) == len(records) == index["archive_history_count"]
                and {r["source"] for r in chosen if r["current"]} == {r["html_path"] for r in index["reports"]},
                "incomplete_full_retention_profile")
    if profile == RECENT_PROFILE:
        require({r["source"] for r in chosen if r["current"]} == {r["html_path"] for r in index["reports"]},
                "incomplete_recent_current_selection")
    rows, additional_bytes, sample = [], 0, None

    def store(relative, payload, *, replace_existing=False):
        require((relative in expected) == replace_existing, "unexpected_stage_path_collision")
        write_bytes(site, relative, payload)
        expected[relative] = hashlib.sha256(payload).hexdigest()

    for record in chosen:
        def accept(masked, payload, reference, sample_eligible):
            nonlocal sample
            if not record["current"]:
                store(record["source"], masked)
            store(record["snapshot"], payload)
            rows.append({**record, "exercise": reference})
            if sample is None and sample_eligible:
                sample = record["snapshot"]
        measured = measure_pair(root, baseline, record, on_verified=accept)
        additional_bytes += measured["html_masked_additional"] + measured["snapshot_masked"]
    require(len(rows) == len(chosen), "historical_row_coverage_mismatch")
    new_index = {**index, "history_count": len(rows),
                 "publication": {**marker, "profile": "historical_candidate",
                                 "scope": "current_reports_and_selected_individual_snapshots",
                                 "historical_profile": profile,
                                 "historical_snapshots_included": True,
                                 "historical_catalog": "relatorios.html",
                                 "complete_snapshots_api": False}}
    index_payload = (json.dumps(new_index, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    page = historical_catalog_html(new_index, profile, rows)
    old_overhead = sum(strict_path(baseline, p).stat().st_size for p in ("data/index.json", "relatorios.html"))
    store("data/index.json", index_payload, replace_existing=True)
    store("relatorios.html", page, replace_existing=True)
    link_count = verify_catalog(site, new_index, rows, page)
    if strict_path(site, "data/dashboard-core.json").exists():
        require(read_json(site, "data/dashboard-core.json") ==
                build_dashboard_core(new_index, read_json(site, "data/dashboard-summary.json")), "core_projection_changed")
    after = stage_file_hashes(site)
    require(after == expected and stage_file_hashes(baseline) == before, "stage_manifest_mismatch")
    unchanged = set(before) - {"data/index.json", "relatorios.html"}
    require(all(after[p] == before[p] for p in unchanged), "operational_file_changed")
    audit = audit_tree(site)
    require(not audit["files_with_findings"] and not audit["unreadable_files"], "stage_identifier_audit_failed")
    footprint = package_footprint(site)
    overhead = len(index_payload) + len(page) - old_overhead
    require(footprint["file_bytes"] == baseline_bytes + additional_bytes + overhead
            and footprint["files"] == len(expected), "package_footprint_mismatch")
    browser = None
    if check_browser:
        require(sample is not None, "no_historical_browser_sample")
        browser = browser_audit(site, history_snapshot=sample)
    return {
        "scope": "disposable_selective_historical_catalog_not_deployed",
        "deployment_authorized": False,
        "profile": profile,
        "catalog_current_reports": len(index["reports"]),
        "selected_individual_snapshots": len(rows),
        "retention_selected_positions": index["archive_history_count"],
        "retention_positions_without_individual_snapshot": index["archive_history_count"] - len(rows),
        "additional_html_files": sum(not row["current"] for row in rows),
        "verified_catalog_links": link_count,
        "preserved_operational_files": len(unchanged),
        "baseline_unchanged": True,
        "financial_catalog_and_api_unchanged": new_index["reports"] == index["reports"] and new_index["api"] == index["api"],
        "catalog_bytes": len(page),
        "catalog_and_index_net_overhead": overhead,
        "package_footprint": footprint,
        "fits_1gb_planning_budget": footprint["file_bytes"] <= BUDGET,
        "budget_gate_enforced": not allow_oversize_measurement,
        "recognized_identifier_occurrences": audit["occurrences"],
        "files_with_recognized_identifiers": audit["files_with_findings"],
        "unreadable_files": audit["unreadable_files"],
        "complete_legacy_urls_preserved": False,
        "complete_snapshots_api_restored": False,
        "historical_html_executed": False,
        "browser": browser,
        "ok": (allow_oversize_measurement or footprint["file_bytes"] <= BUDGET)
              and (not check_browser or browser["passed"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        _, records = selected_records(root)
        with tempfile.TemporaryDirectory(prefix="ebh-historical-catalog-") as temp:
            temp = Path(temp)
            source_stage = temp/"operational"
            baseline = temp/"access"
            result = prepare_candidate(root, source_stage)
            require(result["technical_gate_passed"], "operational_baseline_failed")
            access, _ = prepare_access_variant(source_stage, baseline)
            profiles = {}
            for profile in PROFILES:
                site = temp/"historical"
                profiles[profile] = stage_profile(root, baseline, site, records, profile, check_browser=True)
                shutil.rmtree(site)
            result = {"scope": "disposable_historical_catalog_pilot_not_deployed",
                      "deployment_authorized": False, "package_persisted": False,
                      "operational_access_pages": access["access_pages"],
                      "profiles": profiles, "ok": all(p["ok"] for p in profiles.values())}
    except ProjectionError as error:
        result = {"scope": "disposable_historical_catalog_pilot_not_deployed",
                  "ok": False, "error": str(error), "deployment_authorized": False}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        result = {"scope": "disposable_historical_catalog_pilot_not_deployed",
                  "ok": False, "error": "invalid_or_unreadable_input", "deployment_authorized": False}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
