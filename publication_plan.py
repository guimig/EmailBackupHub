"""Read-only estimate of Pages publication profiles. Never copies or deletes data."""
import argparse
import json
import subprocess
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, unquote, urlsplit

ENTRY_PAGES = ("index.html", "dashboard.html", "relatorios.html", "report-viewer.html")
REQUIRED_DATA = (
    "data/index.json", "data/dashboard-summary.json",
    "data/report-definitions.json", "data/search-index.json",
)
BUDGET_BYTES = 1_000_000_000


def local_path(value):
    """Accept only canonical, root-relative-in-repository local URLs."""
    if not isinstance(value, str) or not value:
        return None
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if url.scheme or url.netloc or not url.path:
        return None
    path = unquote(url.path)
    if path.startswith("/") or "\\" in path or any(ord(c) < 32 for c in path):
        return None
    if any(p in ("", ".", "..") for p in path.split("/")):
        return None
    if PurePosixPath(path).as_posix() != path:
        return None
    return path


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        key = {"a": "href", "link": "href", "script": "src",
               "img": "src", "iframe": "src", "source": "src"}.get(tag)
        if key:
            path = local_path(fields.get(key))
            if path:
                self.paths.add(path)


def links(html):
    parser = PageLinks()
    parser.feed(html)
    return parser.paths


def read_tree(root):
    """Measure the complete tracked working tree without lazy blob fetches.

    Sparse/partial checkouts are rejected: asking git ls-tree -l for blob
    sizes in a blobless clone can fetch individual objects over the network.
    """
    root = Path(root).resolve()
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    files = {}
    missing = 0
    for record in raw.split(b"\x00"):
        if not record:
            continue
        name = record.decode("utf-8")
        path = root / name
        if path.is_symlink():
            continue
        if not path.is_file():
            missing += 1
            continue
        files[name] = path.stat().st_size
    if missing:
        raise RuntimeError(f"Incomplete checkout: {missing} tracked paths are absent. Use a full checkout.")
    return files

def estimate(index, files, entry_contents):
    if not isinstance(index, dict) or not isinstance(index.get("reports"), list):
        raise ValueError("Invalid report catalog")
    requested = set(ENTRY_PAGES) | set(REQUIRED_DATA)
    requested.update(p for p in files if p.startswith("assets/"))
    requested.update(p for p in files if "/" not in p and p.endswith(".html"))
    invalid_catalog_refs = 0
    for report in index["reports"]:
        if not isinstance(report, dict):
            invalid_catalog_refs += 1
            continue
        for field, prefix, suffix in (
            ("html_path", "emails/", ".html"),
            ("json_path", "data/reports/", ".json"),
            ("series_path", "data/series/", ".json"),
        ):
            path = local_path(report.get(field))
            if path and path.startswith(prefix) and path.endswith(suffix):
                requested.add(path)
            else:
                invalid_catalog_refs += 1
        viewer = report.get("viewer_path")
        if viewer:
            try:
                parsed = urlsplit(viewer)
                target = parse_qs(parsed.query).get("report", [])
                if (local_path(viewer) != "report-viewer.html" or
                        target != [report.get("json_path")]):
                    invalid_catalog_refs += 1
            except (TypeError, ValueError):
                invalid_catalog_refs += 1
    entry_links = set()
    for page in ENTRY_PAGES:
        if page not in entry_contents:
            raise ValueError("Missing entry page for analysis")
        entry_links.update(links(entry_contents[page]))
    # Three scenarios, no assumption that preserving catalog HTML preserves
    # all historical direct URLs or dynamic snapshot API clients.
    core = requested & files.keys()
    legacy_catalog = core | (entry_links & files.keys())
    snapshot_paths = {p for p in files if p.startswith("data/snapshots/") and p.endswith(".json")}
    legacy_api = legacy_catalog | snapshot_paths

    def profile(paths):
        size = sum(files[p] for p in paths)
        return {
            "files": len(paths), "bytes": size,
            "fits_1gb_planning_budget": size <= BUDGET_BYTES,
            "entry_links_not_in_profile": len(entry_links - paths),
            "historical_snapshot_files": len(paths & snapshot_paths),
        }

    return {
        "scope": "tracked_worktree_size_not_actual_pages_artifact",
        "deployment_authorized": False,
        "catalog_reports": len(index["reports"]),
        "tracked_regular_files": len(files),
        "tracked_regular_bytes": sum(files.values()),
        "missing_operational_paths": len(requested - files.keys()),
        "invalid_catalog_references": invalid_catalog_refs,
        "entry_page_missing_links": len(entry_links - files.keys()),
        "snapshot_api_advertised": bool((index.get("api") or {}).get("snapshots")),
        "profiles": {
            "operational_candidate": profile(core),
            "preserve_existing_catalog_links": profile(legacy_catalog),
            "preserve_catalog_and_snapshot_api": profile(legacy_api),
        },
        "limitations": [
            "No files copied, deployed, deleted, redacted or changed.",
            "Counts and uncompressed sizes refer to the tracked checkout, not a Pages build or network measurement.",
            "Operational profile omits historical direct URLs and may break existing catalog links.",
            "Dynamic references beyond the index and entry pages need validation.",
            "Public repository and Git history remain public regardless of a Pages subset.",
            "Privacy remediation and compatibility approval are required before deployment.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    index = json.loads((root / "data/index.json").read_text(encoding="utf-8"))
    pages = {page: (root / page).read_text(encoding="utf-8") for page in ENTRY_PAGES}
    result = estimate(index, read_tree(root), pages)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return int(bool(result["missing_operational_paths"] or result["invalid_catalog_references"]))


if __name__ == "__main__":
    raise SystemExit(main())
