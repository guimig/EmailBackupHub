"""Read-only structural identity contract for a generated operational publication.

No finance calculations, no retention, no network. Diagnostics contain codes and
catalog entry numbers only, never arbitrary paths, source text or document IDs.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path

from dashboard_summary import SUMMARY_VERSION, build_dashboard_core, compact_report

SLUG = re.compile(r"[\w-]+\Z", re.UNICODE)
HASH = re.compile(r"[a-f0-9]{64}\Z")


def safe_artifact_path(root, relative):
    if not isinstance(relative, str) or not relative:
        return None
    if any(c in relative for c in "\\:%?#") or any(ord(c) < 32 or ord(c) == 127 for c in relative):
        return None
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    root = Path(root).resolve()
    path = root
    try:
        for part in parts:
            path = path / part
            if path.is_symlink():
                return None
        if not path.resolve().is_relative_to(root):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return path


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def source_hash(document):
    metadata = document.get("metadata") if isinstance(document, dict) else None
    return metadata.get("hash_conteudo") if isinstance(metadata, dict) else None


def audit_publication(root, check_source_files=True):
    errors = []
    checked = 0

    def error(code, entry=0):
        errors.append({"code": code, "entry": entry})

    def read(relative, code, entry=0):
        path = safe_artifact_path(root, relative)
        if path is None:
            error(code, entry)
            return None
        try:
            with path.open(encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, UnicodeError, ValueError):
            error(code, entry)
            return None
        if not isinstance(data, dict):
            error(code, entry)
            return None
        return data

    index = read("data/index.json", "index_unreadable")
    summary = read("data/dashboard-summary.json", "summary_unreadable")
    search = read("data/search-index.json", "search_unreadable")
    if index is None:
        return {"checked_reports": checked, "errors": errors}
    entries = index.get("reports")
    if not isinstance(entries, list) or not entries:
        error("empty_or_invalid_catalog")
        return {"checked_reports": checked, "errors": errors}
    compact = summary.get("reports") if summary else None
    if not isinstance(compact, dict):
        error("summary_invalid")
        compact = {}
    if not isinstance(index.get("generated_at"), str) or not index.get("generated_at"):
        error("index_generation_missing")
    if (not summary or summary.get("summary_version") != SUMMARY_VERSION
            or summary.get("generated_at") != index.get("generated_at")
            or summary.get("schema_version") != index.get("schema_version")):
        error("summary_generation_mismatch")
    search_docs = search.get("documents") if search else None
    search_by_slug = {}
    if not isinstance(search_docs, list):
        error("search_invalid")
    else:
        for item in search_docs:
            slug = item.get("slug") if isinstance(item, dict) else None
            if not isinstance(slug, str) or not SLUG.fullmatch(slug) or slug in search_by_slug:
                error("search_duplicate_or_invalid_slug")
            else:
                search_by_slug[slug] = item
    if not search or search.get("schema_version") != index.get("schema_version"):
        error("search_schema_mismatch")
    search_version = search.get("search_version") if search else None
    expected_search_version = index.get("search_version")
    if (search_version not in (None, "1") or expected_search_version not in (None, "1")
            or (expected_search_version is not None and search_version != expected_search_version)):
        error("search_version_mismatch")
    # Search generated_at is independent by design, unlike index and summary.
    seen = set()
    for number, item in enumerate(entries, 1):
        slug = item.get("slug") if isinstance(item, dict) else None
        if not isinstance(slug, str) or not SLUG.fullmatch(slug) or slug in seen:
            error("catalog_duplicate_or_invalid_slug", number)
            continue
        seen.add(slug)
        checked += 1
        json_path = f"data/reports/{slug}.json"
        series_path = f"data/series/{slug}.json"
        html_path = item.get("html_path")
        if item.get("json_path") != json_path or item.get("series_path") != series_path:
            error("noncanonical_data_path", number)
        if item.get("viewer_path") != f"report-viewer.html?report={json_path}":
            error("viewer_path_mismatch", number)
        html_file = safe_artifact_path(root, html_path)
        if (not isinstance(html_path, str) or not re.fullmatch(
                rf"emails/{re.escape(slug)}/{re.escape(slug)}_\d{{2}}-\d{{2}}-\d{{4}}\.html", html_path)
                or html_file is None or (check_source_files and not html_file.is_file())):
            error("source_path_invalid_or_missing", number)
        reference_date = item.get("date_iso")
        reference_hash = source_hash(item)
        if not valid_date(reference_date) or not isinstance(reference_hash, str) or not HASH.fullmatch(reference_hash):
            error("catalog_identity_invalid", number)
        doc = read(json_path, "report_unreadable", number)
        series = read(series_path, "series_unreadable", number)
        if doc is not None:
            if (doc.get("slug") != slug or doc.get("date_iso") != reference_date
                    or source_hash(doc) != reference_hash or doc.get("html_path") != html_path):
                error("report_identity_mismatch", number)
            if not isinstance(doc.get("columns"), list) or not isinstance(doc.get("rows"), list):
                error("report_structure_invalid", number)
        if series is not None:
            points = series.get("series")
            minimum = series.get("series_min_date")
            if (series.get("slug") != slug or series.get("schema_version") != index.get("schema_version")
                    or series.get("series_date_basis") != "report_extraction"
                    or not valid_date(minimum) or not isinstance(points, list)):
                error("series_identity_invalid", number)
            elif any(not isinstance(point, dict) or not valid_date(point.get("date_iso"))
                     or not isinstance(point.get("hash_conteudo"), str)
                     or not HASH.fullmatch(point["hash_conteudo"]) for point in points):
                error("series_point_invalid", number)
            elif (valid_date(reference_date) and reference_date >= minimum
                  and not any(point.get("date_iso") == reference_date
                              and point.get("hash_conteudo") == reference_hash for point in points)):
                error("current_position_missing_from_series", number)
        entry = compact.get(slug)
        if doc is not None and series is not None:
            if not isinstance(entry, dict) or entry != compact_report(doc, series):
                error("summary_content_mismatch", number)
        item_search = search_by_slug.get(slug)
        if (not isinstance(item_search, dict) or item_search.get("date_iso") != reference_date
                or item_search.get("json_path") != json_path or item_search.get("html_path") != html_path):
            error("search_identity_mismatch", number)
        elif search_version == "1" and (item_search.get("hash_conteudo") != reference_hash
                                       or not isinstance(item_search.get("text"), str)):
            error("search_source_revision_mismatch", number)
    if set(compact) != seen:
        error("summary_coverage_mismatch")
    if set(search_by_slug) != seen:
        error("search_coverage_mismatch")
    # Optional for legacy and sparse publications; if present, it must be the
    # exact versioned projection of the integral summary, not an independent source.
    core_path = Path(root) / "data/dashboard-core.json"
    if core_path.exists() or core_path.is_symlink():
        core = read("data/dashboard-core.json", "core_unreadable")
        try:
            if core != build_dashboard_core(index, summary):
                error("core_projection_mismatch")
        except (ValueError, TypeError, KeyError, AttributeError):
            error("core_baseline_invalid")
    return {"checked_reports": checked, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--skip-source-files", action="store_true",
                        help="Check metadata only in a read-only sparse checkout; production must check HTML existence.")
    args = parser.parse_args()
    result = audit_publication(args.root, check_source_files=not args.skip_source_files)
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
