"""Build a disposable operational Pages candidate; never publish or modify the source.

The candidate has only current reports and consolidated series. Historical
catalog links and the snapshot API are explicitly out of scope. This is a
technical pilot, not approval to publish or a general personal-data guarantee.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import quote

from dashboard_summary import build_dashboard_core
from privacy_audit import audit_tree
from privacy_redaction import identifier_counts, mask_personal_identifiers, redact_public_value
from storage_inventory import category

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")
ENTRY = ("index.html", "dashboard.html", "report-viewer.html")
SHARED_DATA = ("data/report-definitions.json", "data/search-index.json", "data/dashboard-summary.json")
BUDGET = 1_000_000_000


def checked_path(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative or relative.startswith("/"):
        raise ValueError("Unsafe relative source path")
    if any(part in ("", ".", "..") for part in relative.split("/")):
        raise ValueError("Unsafe relative source path")
    root = Path(root).resolve()
    path = root / relative
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError("Unsafe source path")
    return path


def catalog(root):
    data = json.loads(checked_path(root, "data/index.json").read_text(encoding="utf-8"))
    reports = data.get("reports")
    if not isinstance(reports, list) or not reports or not data.get("generated_at"):
        raise ValueError("Invalid or empty financial catalog")
    seen = set()
    for report in reports:
        slug = report.get("slug")
        if not isinstance(slug, str) or not SLUG.fullmatch(slug) or slug in seen:
            raise ValueError("Invalid or duplicate catalog slug")
        seen.add(slug)
        if report.get("json_path") != f"data/reports/{slug}.json":
            raise ValueError("Unexpected current report path")
        if report.get("series_path") != f"data/series/{slug}.json":
            raise ValueError("Unexpected series path")
        source = report.get("html_path")
        if not isinstance(source, str) or not re.fullmatch(
                rf"emails/{re.escape(slug)}/{re.escape(slug)}_\d{{2}}-\d{{2}}-\d{{4}}\.html", source):
            raise ValueError("Unexpected current source HTML path")
        checked_path(root, source)
        expected = (report.get("metadata") or {}).get("hash_conteudo")
        if not isinstance(expected, str) or not HEX.fullmatch(expected):
            raise ValueError("Missing or invalid source revision hash")
    return data


def source_patterns(root):
    return ["/" + report["html_path"] for report in catalog(root)["reports"]]


def write_bytes(destination, relative, payload):
    path = checked_path(destination, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def write_json(destination, relative, data):
    write_bytes(destination, relative, (json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8"))


def read_json(root, relative):
    return json.loads(checked_path(root, relative).read_text(encoding="utf-8"))


def mask_html(raw):
    # Preserve markup/financial table semantics. Entity-encoded or other
    # residual known identifiers are checked after masking and block the pilot.
    text = raw.decode("utf-8", errors="strict")
    masked = mask_personal_identifiers(text)
    if any(identifier_counts(html.unescape(masked)).values()):
        raise ValueError("Residual recognizable identifiers in candidate HTML")
    return masked.encode("utf-8")


def source_hashes(raw):
    text = raw.decode("utf-8", errors="strict")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    return hashlib.sha256(raw).hexdigest(), hashlib.sha256(normalized).hexdigest()


def finance_signature(doc):
    """Evidence fields that must never change during known-identifier masking."""
    return (
        doc.get("slug"), doc.get("date_iso"), doc.get("columns"),
        doc.get("metrics"), len(doc.get("rows") or []),
        len(doc.get("totals") or []), len(doc.get("row_types") or []),
        (doc.get("metadata") or {}).get("hash_conteudo"),
    )


def numeric_leaves(value):
    """Ignore source UID only; otherwise preserve every numeric JSON leaf."""
    if isinstance(value, dict):
        for key in sorted(value):
            if key != "fonte_email_uid":
                yield from numeric_leaves(value[key])
    elif isinstance(value, list):
        for item in value:
            yield from numeric_leaves(item)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield value


def redact_json(data):
    clean = redact_public_value(data)
    if list(numeric_leaves(data)) != list(numeric_leaves(clean)):
        raise ValueError("Redaction altered numeric JSON values")
    return clean


def current_catalog(index):
    clean = redact_json(index)
    clean["archive_history_count"] = clean.get("history_count", 0)
    clean["history_count"] = 0
    clean.setdefault("api", {}).pop("snapshots", None)
    clean["publication"] = {
        "profile": "operational_candidate",
        "scope": "current_reports_and_consolidated_series_only",
        "historical_snapshots_included": False,
        "deployment_authorized": False,
        "source_hash_basis": "original_html_before_publication_masking",
    }
    return clean


def current_catalog_html(index):
    rows = []
    for report in index["reports"]:
        title = html.escape(str(report.get("title") or report["slug"]))
        date = html.escape(str(report.get("date") or report.get("date_iso") or ""))
        def link(path, label):
            return f'<a href="{html.escape(path, quote=True)}">{label}</a>'
        viewer = "report-viewer.html?report=" + quote(report["json_path"], safe="")
        refs = " · ".join((
            link(viewer, "Visualizar"), link(report["html_path"], "HTML"),
            link(report["json_path"], "JSON"), link(report["series_path"], "Série"),
        ))
        rows.append(f"<tr><th scope=\"row\">{title}</th><td>{date}</td><td>{refs}</td></tr>")
    return """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Relatórios — homologação operacional</title><link rel="stylesheet" href="assets/css/dashboard.css"></head>
<body><main style="max-width:1100px;margin:2rem auto;padding:1rem">
<h1>Relatórios disponíveis no piloto</h1>
<p><a href="dashboard.html">Painel financeiro</a> · <a href="index.html">Início</a></p>
<p role="status">Esta versão de homologação contém os relatórios atuais de cada tipo e suas séries consolidadas.
As versões históricas individuais e a API de snapshots não estão incluídas. Isso não significa exclusão do acervo.</p>
<div style="overflow-x:auto"><table><thead><tr><th>Relatório</th><th>Data</th><th>Acesso</th></tr></thead>
<tbody>""" + "\n".join(rows) + "</tbody></table></div></main></body></html>\n"


def prepare_candidate(root, destination):
    root, destination = Path(root).resolve(), Path(destination).resolve()
    if destination == root or destination.is_relative_to(root) or root.is_relative_to(destination):
        raise ValueError("Candidate directory must be separate from the source tree")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Candidate directory must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    index = catalog(root)
    published_index = current_catalog(index)
    summary = read_json(root, "data/dashboard-summary.json")
    if summary.get("summary_version") != "1" or summary.get("generated_at") != index["generated_at"]:
        raise ValueError("Dashboard summary and catalog versions disagree")
    search = read_json(root, "data/search-index.json")
    search_version = search.get("search_version")
    if (search.get("schema_version") != index.get("schema_version")
            or search_version not in (None, "1")
            or index.get("search_version") not in (None, "1")
            or (index.get("search_version") is not None
                and search_version != index.get("search_version"))):
        raise ValueError("Search index version disagrees with catalog")
    search_docs = search.get("documents")
    if not isinstance(search_docs, list) or any(not isinstance(item, dict) or
            not isinstance(item.get("slug"), str) or not isinstance(item.get("text"), str)
            for item in search_docs):
        raise ValueError("Invalid search document")
    search_entries = {doc["slug"]: doc for doc in search_docs}
    if len(search_entries) != len(search_docs) or set(search_entries) != {r["slug"] for r in index["reports"]}:
        raise ValueError("Search index and report catalog coverage disagree")
    # A legacy checkout may not yet contain the optional core. Do not invent
    # evidence of its publication; otherwise verify the exact source projection.
    core_path = checked_path(root, "data/dashboard-core.json")
    core = None
    if core_path.exists():
        core = read_json(root, "data/dashboard-core.json")
        if core != build_dashboard_core(index, summary):
            raise ValueError("Dashboard core disagrees with source projection")

    for name in ENTRY:
        write_bytes(destination, name, checked_path(root, name).read_bytes())
    for directory in ("assets/css", "assets/js"):
        folder = checked_path(root, directory)
        if not folder.is_dir():
            raise ValueError("Required frontend assets are unavailable")
        for path in sorted(folder.rglob("*")):
            if path.is_file() and not path.is_symlink():
                relative = path.relative_to(root).as_posix()
                if path.suffix not in (".css", ".js"):
                    raise ValueError("Unreviewed frontend asset type")
                write_bytes(destination, relative, checked_path(root, relative).read_bytes())

    verified_reports = 0
    masked_html_files = 0
    for report, public_report in zip(index["reports"], published_index["reports"]):
        slug, source, json_path, series_path = (report[k] for k in ("slug", "html_path", "json_path", "series_path"))
        expected = report["metadata"]["hash_conteudo"]
        raw = checked_path(root, source).read_bytes()
        blob_hash, normalized_hash = source_hashes(raw)
        if expected not in (blob_hash, normalized_hash):
            raise ValueError("Current HTML does not match its catalog source hash")
        masked = mask_html(raw)
        masked_html_files += int(masked != raw)
        write_bytes(destination, source, masked)
        # Preserve original root-report URL but redact its content independently.
        root_name = slug + ".html"
        root_raw = checked_path(root, root_name).read_bytes()
        root_masked = mask_html(root_raw)
        masked_html_files += int(root_masked != root_raw)
        write_bytes(destination, root_name, root_masked)

        doc = read_json(root, json_path)
        if doc.get("slug") != slug or doc.get("html_path") != source or doc.get("date_iso") != report.get("date_iso"):
            raise ValueError("Current report identity does not match catalog")
        if (doc.get("metadata") or {}).get("hash_conteudo") != expected:
            raise ValueError("Current report hash does not match catalog")
        compact = (summary.get("reports") or {}).get(slug) or {}
        if compact.get("date_iso") != doc.get("date_iso") or (compact.get("metadata") or {}).get("hash_conteudo") != expected:
            raise ValueError("Compact and detailed report versions disagree")
        search_doc = search_entries[slug]
        if (search_doc.get("date_iso") != doc.get("date_iso")
                or search_doc.get("json_path") != json_path or search_doc.get("html_path") != source
                or (search_version == "1" and search_doc.get("hash_conteudo") != expected)):
            raise ValueError("Search entry and current report versions disagree")

        clean = redact_json(doc)
        if finance_signature(clean) != finance_signature(doc):
            raise ValueError("Redaction altered financial report evidence")
        clean["publication_source"] = {
            "source_hash_basis": "original_html_before_publication_masking",
            "original_blob_sha256": blob_hash,
            "candidate_html_sha256": hashlib.sha256(masked).hexdigest(),
            "masked": masked != raw,
        }
        public_report["publication_source"] = clean["publication_source"]
        write_json(destination, json_path, clean)
        series = read_json(root, series_path)
        if series.get("slug") != slug or not isinstance(series.get("series"), list):
            raise ValueError("Invalid consolidated report series")
        write_json(destination, series_path, redact_json(series))
        verified_reports += 1

    for relative in SHARED_DATA:
        write_json(destination, relative, redact_json(read_json(root, relative)))
    if core is not None:
        candidate_core = build_dashboard_core(published_index, read_json(destination, "data/dashboard-summary.json"))
        if candidate_core != redact_json(core):
            raise ValueError("Redacted core disagrees with candidate projection")
        write_json(destination, "data/dashboard-core.json", candidate_core)
    write_json(destination, "data/index.json", published_index)
    write_bytes(destination, "relatorios.html", current_catalog_html(published_index).encode("utf-8"))
    write_bytes(destination, ".nojekyll", b"")

    audit = audit_tree(destination)
    files = [p for p in destination.rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in files)
    result = {
        "scope": "disposable_operational_candidate_not_deployed",
        "deployment_authorized": False,
        "report_count": verified_reports,
        "files": len(files),
        "bytes": size,
        "fits_planning_budget": size <= BUDGET,
        "html_files_with_masking": masked_html_files,
        "recognized_identifier_occurrences": audit["occurrences"],
        "files_with_recognized_identifiers": audit["files_with_findings"],
        "unreadable_files": audit["unreadable_files"],
        "dashboard_core_verified": core is not None,
        "search_source_hashes_verified": search_version == "1",
        "historical_snapshot_files": 0,
        "archive_history_count": published_index["archive_history_count"],
        "catalog_links_omitted_by_design": True,
        "limitations": [
            "No deployment or change to the repository or Pages configuration.",
            "No historical individual snapshots or full historical catalog in candidate.",
            "Known-identifier patterns only; not a general privacy certification.",
            "External HTML and application behavior require separate security and browser review.",
            "Source repository and Git history remain public until separately remediated.",
        ],
    }
    result["technical_gate_passed"] = (
        result["fits_planning_budget"] and not result["files_with_recognized_identifiers"] and not result["unreadable_files"]
    )
    return result


def audit_root_html_equivalence(site):
    """Read-only content comparison of staged root/source HTML pairs.

    The root generator reads text with universal newlines, masks it and adds
    a fixed date footer. Match that exact format, not a fuzzy HTML comparison.
    Content equality is only a prerequisite for evaluating alternative URLs.
    """
    groups = {key: {"files": 0, "root_bytes": 0} for key in (
        "identical", "generated_footer", "different", "date_unverified"
    )}
    for report in catalog(site)["reports"]:
        source = checked_path(site, report["html_path"])
        root = checked_path(site, report["slug"] + ".html")
        root_bytes = root.stat().st_size
        try:
            day = date.fromisoformat(report["date_iso"])
            if day.isoformat() != report["date_iso"] or not source.name.endswith(
                    "_" + day.strftime("%d-%m-%Y") + ".html"):
                raise ValueError("Date identity not verified")
        except (KeyError, TypeError, ValueError):
            status = "date_unverified"
        else:
            source_text = source.read_text(encoding="utf-8")
            root_text = root.read_text(encoding="utf-8")
            footer = (
                "\n        <div style=\"margin-top: 40px; color: #8b949e; border-top: 1px solid #30363d; padding-top: 20px;\">\n"
                "            <p>Relatório gerado em: " + day.strftime("%d/%m/%Y") + "</p>\n"
                "        </div>\n        "
            )
            if root_text == source_text:
                status = "identical"
            elif root_text == source_text + footer:
                status = "generated_footer"
            else:
                status = "different"
        groups[status]["files"] += 1
        groups[status]["root_bytes"] += root_bytes
    return {
        "scope": "staged_root_html_content_only_read_only",
        "groups": groups,
        "checked": sum(group["files"] for group in groups.values()),
        "root_bytes": sum(group["root_bytes"] for group in groups.values()),
        "content_match_files": groups["identical"]["files"] + groups["generated_footer"]["files"],
        "raw_byte_ceiling_before_alias_overhead": groups["identical"]["root_bytes"] + groups["generated_footer"]["root_bytes"],
        "newline_normalized": True,
        "relative_resources_and_browser_behavior_verified": False,
        "deployment_authorized": False,
    }


class ByteCounter:
    """A write-only sink: measure the stream, never retain the package."""
    def __init__(self, downstream=None):
        self.downstream = downstream
        self.bytes = 0

    def write(self, data):
        if self.downstream is not None:
            self.downstream.write(data)
        self.bytes += len(data)
        return len(data)

    def flush(self):
        if self.downstream is not None:
            self.downstream.flush()


def package_footprint(site):
    """Simulate a deterministic tar/gzip of the disposable site, not Pages ZIP."""
    site = Path(site).resolve()
    if not site.is_dir():
        raise ValueError("Candidate directory missing")
    entries = []
    groups = {}
    for path in sorted(site.rglob("*")):
        if path.is_symlink() or not path.resolve().is_relative_to(site):
            raise ValueError("Unsafe candidate entry")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Unsupported candidate entry")
        relative = path.relative_to(site).as_posix()
        size = path.stat().st_size
        bucket = groups.setdefault(category(relative), {"files": 0, "bytes": 0})
        bucket["files"] += 1
        bucket["bytes"] += size
        entries.append((path, relative, size))
    compressed = ByteCounter()
    with gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=0, compresslevel=6) as stream:
        raw_tar = ByteCounter(stream)
        with tarfile.open(fileobj=raw_tar, mode="w|", format=tarfile.PAX_FORMAT) as archive:
            for path, relative, size in entries:
                header = tarfile.TarInfo(relative)
                header.size = size
                header.mode = 0o644
                with path.open("rb") as content:
                    archive.addfile(header, content)
    return {
        "scope": "discarded_tar_gzip_simulation_not_pages_artifact",
        "files": len(entries),
        "file_bytes": sum(size for _, _, size in entries),
        "tar_bytes": raw_tar.bytes,
        "gzip_bytes": compressed.bytes,
        "gzip_level": 6,
        "groups": groups,
        "package_persisted": False,
    }


def browser_audit(site):
    script = Path(__file__).resolve().parent / "tests" / "candidate_browser_smoke.cjs"
    try:
        run = subprocess.run(["node", str(script), str(site)], capture_output=True, text=True, timeout=240)
        result = json.loads(run.stdout)
        if not isinstance(result, dict) or not isinstance(result.get("runs"), list):
            raise ValueError("Invalid browser result")
        # Only fixed harness check names, booleans and counts; never output DOM
        # dumps, stderr, browser console or CSV content.
        result["passed"] = run.returncode == 0 and result.get("passed") is True
        return result
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"passed": False, "checks": 0, "runs": [], "error": "browser_result_unavailable"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--source-patterns", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--browser-check", action="store_true")
    parser.add_argument("--measure-package", action="store_true")
    args = parser.parse_args()
    if args.source_patterns:
        print("\n".join(source_patterns(args.root)))
        return 0
    # The stage is always discarded. The only exported artifact is a counts-only report.
    try:
        with tempfile.TemporaryDirectory(prefix="emailbackuphub-candidate-") as temp:
            site = Path(temp) / "site"
            result = prepare_candidate(args.root, site)
            if args.measure_package and result["technical_gate_passed"]:
                footprint = package_footprint(site)
                if footprint["files"] != result["files"] or footprint["file_bytes"] != result["bytes"]:
                    raise ValueError("Candidate footprint changed")
                result["package_footprint"] = footprint
                result["root_html_equivalence"] = audit_root_html_equivalence(site)
            if args.browser_check and result["technical_gate_passed"]:
                result["browser"] = browser_audit(site)
                result["technical_gate_passed"] = result["browser"]["passed"]
    except (OSError, ValueError, TypeError, KeyError) as error:
        # Avoid printing filenames or content from the source documents.
        print(json.dumps({"scope": "candidate_not_deployed", "technical_gate_passed": False,
                          "error_type": type(error).__name__}))
        return 1
    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    print(output, end="")
    return 0 if result["technical_gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
