"""E06p: assemble a disposable historical site with separate derived HTML views.

The original URLs are explicit availability interstitials, not silently
substituted originals. Source hashes in the financial JSONs remain intact.
No deployment, upload, alteration of the checkout, or source HTML execution.
"""
from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import tempfile

from audit_migration_readiness import selected_paths
from dashboard_summary import build_dashboard_core
from historical_catalog_pilot import stage_profile, verify_catalog
from historical_publication_pilot import (
    EXPLORATORY_PROFILES, FULL_RETENTION_PROFILE, MEASUREMENT_PROFILES, RECENT_PROFILE,
    ProjectionError, profile_includes, report_dates, require, selected_records, strict_path,
)
from passive_table_pilot import project
from privacy_audit import audit_tree
from publication_candidate import (
    ACCESS_CSP, BUDGET, HEX, browser_audit, catalog, package_footprint,
    prepare_access_variant, prepare_candidate, read_json, stage_file_hashes,
    verify_access_page, write_bytes,
)

PROFILE = "monthly_and_year_boundaries"
MANIFEST = "data/publication-views.json"
REPRESENTATION = "unavailable_interstitial_and_separate_passive_view"


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def view_path(source):
    require(isinstance(source, str) and source.startswith("emails/")
            and source.endswith(".html") and len(source.split("/")) == 3
            and all(part not in ("", ".", "..") for part in source.split("/"))
            and "\\" not in source, "invalid_view_source_path")
    return "data/views/" + source.removeprefix("emails/")


def interstitial(source, view):
    require(view == view_path(source), "view_path_mismatch")
    href = posixpath.relpath(view, posixpath.dirname(source))
    require(posixpath.normpath(posixpath.join(posixpath.dirname(source), href)) == view,
            "interstitial_target_mismatch")
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            f'<meta http-equiv="Content-Security-Policy" content="{ACCESS_CSP}">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Disponibilidade da fonte - piloto</title>'
            '<style>body{font-family:system-ui,sans-serif;margin:2rem;line-height:1.6}'
            'main{max-width:48rem}</style></head><body><main>'
            '<h1>HTML original indisponivel neste pacote experimental</h1>'
            '<p>O documento de origem nao faz parte deste pacote. Isso nao indica exclusao do acervo.</p>'
            '<p>A visualizacao derivada preserva o modelo textual das celulas, '
            'nao e o arquivo original nem comprova fechamento contabil ou equivalencia de impressao.</p>'
            f'<p><a href="{html.escape(href, quote=True)}">Abrir visualizacao passiva derivada</a></p>'
            '</main></body></html>').encode("utf-8")


class InterstitialInspection(HTMLParser):
    ALLOWED = {"html", "head", "meta", "title", "style", "body", "main", "h1", "p", "a"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.csp = []
        self.invalid = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if (tag not in self.ALLOWED or len(values) != len(attrs)
                or any(k.startswith("on") or k in ("src", "srcdoc", "action", "target", "download")
                       for k in values) or ("href" in values and tag != "a")):
            self.invalid = True
        if tag == "a":
            self.links.append(values.get("href"))
        if tag == "meta" and "http-equiv" in values:
            if values["http-equiv"].lower() != "content-security-policy":
                self.invalid = True
            else:
                self.csp.append(values.get("content"))


def verify_interstitial(site, source, view, payload):
    inspection = InterstitialInspection()
    inspection.feed(payload.decode("utf-8"))
    inspection.close()
    href = posixpath.relpath(view, posixpath.dirname(source))
    require(not inspection.invalid and inspection.links == [href]
            and inspection.csp == [ACCESS_CSP]
            and payload == interstitial(source, view)
            and strict_path(site, view).is_file(), "invalid_interstitial")


def updated_document(doc, entry):
    prior = doc.get("publication_source")
    require(doc.get("html_path") == entry["source_path"]
            and (doc.get("metadata") or {}).get("hash_conteudo") == entry["source_hash"]
            and isinstance(prior, dict)
            and prior.get("candidate_html_sha256") == entry["masked_source_sha256"]
            and isinstance(prior.get("original_blob_sha256"), str)
            and HEX.fullmatch(prior["original_blob_sha256"])
            and prior.get("source_hash_basis") == "original_html_before_publication_masking"
            and type(prior.get("masked")) is bool, "document_projection_identity_mismatch")
    marker = dict(prior)
    marker.pop("candidate_html_sha256")
    marker.update({
        "source_html_available": False,
        "source_path_representation": "unavailable_interstitial",
        "masked_source_sha256": entry["masked_source_sha256"],
        "source_path_sha256": entry["interstitial_sha256"],
        "passive_view_path": entry["view_path"],
        "passive_view_sha256": entry["view_sha256"],
        "passive_view_is_original": False,
    })
    # Preserve every financial field and its original source identity. The
    # masked original hash is evidence, not the hash of either new resource.
    return {**doc, "publication_source": marker}


def transform_site(site, scratch, records, *, profile=PROFILE, check_browser=False,
                   allow_oversize_measurement=False):
    site, scratch = Path(site).resolve(), Path(scratch).resolve()
    require(site.is_relative_to(scratch) and site != scratch
            and site.is_dir() and scratch.is_dir(), "site_not_disposable")
    require(profile in MEASUREMENT_PROFILES, "unknown_historical_profile")
    require(not allow_oversize_measurement or profile in EXPLORATORY_PROFILES, "oversize_measurement_not_allowed")
    index = catalog(site)
    marker = index.get("publication") or {}
    require(marker.get("profile") == "historical_candidate"
            and marker.get("historical_profile") == profile
            and marker.get("deployment_authorized") is False
            and "source_representation" not in marker, "invalid_historical_stage")
    current_dates = report_dates(index)
    chosen = [row for row in records if profile_includes(profile, row, current_dates=current_dates)]
    require(len(chosen) == index.get("history_count") and bool(chosen), "invalid_snapshot_scope")
    if profile == FULL_RETENTION_PROFILE:
        require(len(chosen) == len(records) == index["archive_history_count"]
                and {r["source"] for r in chosen if r["current"]} == {r["html_path"] for r in index["reports"]},
                "incomplete_full_retention_profile")
    if profile == RECENT_PROFILE:
        require({r["source"] for r in chosen if r["current"]} == {r["html_path"] for r in index["reports"]},
                "incomplete_recent_current_selection")
    paths, snapshots, hashes = selected_paths(index, records, profiles=MEASUREMENT_PROFILES)
    source_set = paths[profile]
    before = stage_file_hashes(site)
    expected = dict(before)
    require({p for p in before if p.startswith("emails/")} == source_set
            and {p for p in before if p.startswith("data/snapshots/")} == snapshots[profile]
            and not any(p.startswith("data/views/") for p in before)
            and MANIFEST not in before, "unexpected_stage_scope")
    for report in index["reports"]:
        root_page = strict_path(site, report["slug"]+".html").read_bytes()
        require(b'data-pilot-access-page="1"' in root_page, "root_original_not_removed_in_baseline")
        verify_access_page(site, report, root_page)

    changed, added = set(), set()
    entries = {}
    input_bytes = output_bytes = stub_bytes = 0

    def store(relative, payload, *, replace):
        require((relative in expected) == replace, "unexpected_destination_collision")
        digest = sha(payload)
        require(not replace or expected[relative] != digest, "expected_change_not_observed")
        write_bytes(site, relative, payload)
        expected[relative] = digest
        (changed if replace else added).add(relative)

    for source in sorted(source_set):
        raw = strict_path(site, source).read_bytes()
        require(sha(raw) == before[source], "stage_input_changed")
        output, stats = project(raw)
        require(not stats.get("outside_cell_nonwhitespace_chars")
                and not stats.get("implicit_cell_closures")
                and not stats.get("implicit_row_closures"), "projection_requires_context_review")
        view = view_path(source)
        derived = output.encode("utf-8")
        stub = interstitial(source, view)
        entry = {"source_path": source, "source_hash": hashes[source],
                 "masked_source_sha256": sha(raw), "view_path": view,
                 "view_sha256": sha(derived), "interstitial_sha256": sha(stub),
                 "source_html_available": False, "view_is_original": False}
        store(view, derived, replace=False)
        verify_interstitial(site, source, view, stub)
        store(source, stub, replace=True)
        entries[source] = entry
        input_bytes += len(raw)
        output_bytes += len(derived)
        stub_bytes += len(stub)

    current = []
    sample = None
    for report in index["reports"]:
        source = report["html_path"]
        entry = entries[source]
        doc = read_json(site, report["json_path"])
        require(doc.get("publication_source") == report.get("publication_source")
                and doc.get("slug") == report.get("slug")
                and doc.get("date_iso") == report.get("date_iso"), "current_document_identity_mismatch")
        clean = updated_document(doc, entry)
        store(report["json_path"], json_bytes(clean), replace=True)
        current.append(updated_document(report, entry))
        name = report["slug"]+".html"
        page = strict_path(site, name).read_bytes()
        page = page.replace("HTML da fonte com mascaramento aplicado".encode(),
                            "página de disponibilidade da fonte e sua visualização derivada".encode())
        page = page.replace(b"Abrir HTML da fonte", "Disponibilidade / visualização passiva".encode())
        verify_access_page(site, report, page)
        store(name, page, replace=True)
    for row in chosen:
        doc = read_json(site, row["snapshot"])
        require(doc.get("slug") == row["slug"] and doc.get("date_iso") == row["date_iso"],
                "historical_document_identity_mismatch")
        clean = updated_document(doc, entries[row["source"]])
        store(row["snapshot"], json_bytes(clean), replace=True)
        if (sample is None and not row["current"] and doc.get("rows")
                and (doc.get("metadata") or {}).get("row_count") == len(doc["rows"])
                and doc.get("date") == row["date_iso"][8:10]+"/"+row["date_iso"][5:7]+"/"+row["date_iso"][:4]):
            sample = row["snapshot"]

    new_index = {**index, "reports": current, "publication": {
        **marker, "source_representation": REPRESENTATION,
        "source_html_available": False, "passive_view_manifest": MANIFEST,
        "passive_views_are_originals": False}}
    store("data/index.json", json_bytes(new_index), replace=True)
    page = strict_path(site, "relatorios.html").read_bytes().replace(
        b">HTML</a>", ">Fonte / visualização passiva</a>".encode())
    links = verify_catalog(site, new_index, chosen, page)
    store("relatorios.html", page, replace=True)
    store(MANIFEST, json_bytes({
        "schema_version": "1", "scope": "disposable_derived_view_manifest",
        "deployment_authorized": False, "representation": REPRESENTATION,
        "entries": [entries[p] for p in sorted(entries)],
    }), replace=False)
    if strict_path(site, "data/dashboard-core.json").is_file():
        require(read_json(site, "data/dashboard-core.json") ==
                build_dashboard_core(new_index, read_json(site, "data/dashboard-summary.json")),
                "dashboard_core_projection_changed")
    after = stage_file_hashes(site)
    require(after == expected and set(after)-set(before) == added
            and {p for p in before if before[p] != after[p]} == changed
            and len(added) == len(source_set)+1, "unexpected_stage_mutation")
    # Audit includes data/views/ and the explicit interstitials; known patterns
    # only. The source and all generated financial tables remain untouched.
    audit = audit_tree(site)
    require(not audit["files_with_findings"] and not audit["unreadable_files"],
            "stage_identifier_audit_failed")
    footprint = package_footprint(site)
    browser = None
    if check_browser:
        require(sample is not None, "missing_browser_history_sample")
        # Existing harness never serves imported emails HTML. It checks the
        # dashboard, catalog and JSON viewer against actual staged data.
        browser = browser_audit(site, history_snapshot=sample)
    return {
        "scope": "disposable_passive_historical_package_not_deployed",
        "deployment_authorized": False, "profile": profile,
        "current_reports": len(current), "historical_snapshots": len(chosen),
        "source_interstitials": len(entries), "separate_passive_views": len(entries),
        "source_html_available": False, "source_html_executed": False,
        "passive_real_html_executed": False,
        "source_masked_input_bytes": input_bytes, "passive_view_bytes": output_bytes,
        "interstitial_bytes": stub_bytes, "catalog_links_verified": links,
        "financial_json_documents_preserved_except_representation_metadata": len(current)+len(chosen),
        "unchanged_baseline_files": len(before)-len(changed),
        "changed_staged_files": len(changed), "added_staged_files": len(added),
        "complete_legacy_urls_preserved": False,
        "source_link_labels_in_js_reviewed": bool(check_browser and browser["passed"]),
        "recognized_identifier_occurrences": audit["occurrences"],
        "files_with_recognized_identifiers": audit["files_with_findings"],
        "package_footprint": footprint, "browser": browser,
        "fits_1gb_planning_budget": footprint["file_bytes"] <= BUDGET,
        "budget_gate_enforced": not allow_oversize_measurement,
        "ok": (allow_oversize_measurement or footprint["file_bytes"] <= BUDGET)
              and (not check_browser or browser["passed"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        _, records = selected_records(root)
        with tempfile.TemporaryDirectory(prefix="ebh-passive-package-") as directory:
            scratch = Path(directory)
            original, access, site = (scratch/p for p in ("operational", "access", "historical"))
            base = prepare_candidate(root, original)
            require(base["technical_gate_passed"], "operational_baseline_failed")
            access_result, _ = prepare_access_variant(original, access)
            require(access_result["unmodified_root_reports"] == 0, "root_reports_not_all_access_pages")
            historical = stage_profile(root, access, site, records, PROFILE)
            require(historical["ok"], "historical_baseline_failed")
            result = transform_site(site, scratch, records, check_browser=True)
            result["historical_baseline_footprint"] = historical["package_footprint"]
            result["package_persisted"] = False
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        result = {"scope": "disposable_passive_historical_package_not_deployed",
                  "deployment_authorized": False, "ok": False,
                  "error": "invalid_or_unreadable_stage"}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
