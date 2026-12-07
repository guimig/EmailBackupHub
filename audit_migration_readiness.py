"""Read-only migration impact and static imported-HTML feature audit.

No document is executed, copied, sanitized for publication, or sent anywhere.
Only aggregates are printed. Findings are review indicators, not an exploit
assessment or a proof of safety when absent.
"""
from __future__ import annotations

import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from historical_publication_pilot import (
    PROFILES, RECENT_PROFILE, ProjectionError, profile_includes, report_dates, require, selected_records, strict_path,
)
from publication_candidate import ENTRY, mask_html, source_hashes
from publication_plan import local_path

ALL_PROFILES = ("operational", *PROFILES)
ACTIVE_TAGS = frozenset({"script", "iframe", "frame", "frameset", "object", "embed",
                         "applet", "form", "base", "svg", "math", "portal", "template"})
URL_ATTRS = frozenset({"href", "src", "action", "formaction", "poster", "data", "background",
                        "cite", "longdesc", "xlink:href", "manifest", "profile", "codebase",
                        "archive", "classid", "ping"})
CSS_REFERENCE = re.compile(r"url\s*\(|@import\b|expression\s*\(|-moz-binding\b|behavior\s*:", re.I)
SCHEME_CONTROLS = re.compile(r"[\x00-\x20\x7f]+")


class LegacyLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.source_paths = set()
        self.root_paths = set()
        self.invalid_source_links = 0

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not isinstance(href, str):
            return
        path = local_path(href)
        if path and path.startswith("emails/") and path.endswith(".html"):
            self.source_paths.add(path)
        elif href.startswith("emails/"):
            self.invalid_source_links += 1
        elif path and "/" not in path and path.endswith(".html") and path not in (*ENTRY, "relatorios.html"):
            self.root_paths.add(path)


def selected_paths(index, records, *, profiles=PROFILES):
    current = {r["html_path"]: r["metadata"]["hash_conteudo"] for r in index["reports"]}
    names = ("operational", *profiles)
    sources = {name: set(current) for name in names}
    snapshots = {name: set() for name in names}
    expected = dict(current)
    current_dates = report_dates(index) if RECENT_PROFILE in profiles else None
    for record in records:
        for name, reasons in profiles.items():
            if profile_includes(name, record, current_dates=current_dates, reasons=reasons):
                sources[name].add(record["source"])
                snapshots[name].add(record["snapshot"])
        prior = expected.setdefault(record["source"], record["digest"])
        require(prior == record["digest"], "source_identity_conflict")
    require(set(expected) == set.union(*sources.values()), "source_selection_mismatch")
    return sources, snapshots, expected


def route_impact(index, records, tracked, catalog_html):
    sources, snapshots, _ = selected_paths(index, records)
    parser = LegacyLinks()
    parser.feed(catalog_html)
    parser.close()
    require(bool(parser.source_paths), "empty_legacy_source_catalog")
    legacy = parser.source_paths
    tracked = set(tracked)
    legacy_existing = legacy & tracked
    roots = {r["slug"] + ".html" for r in index["reports"]}
    tracked_snapshots = {p for p in tracked if p.startswith("data/snapshots/") and p.endswith(".json")}
    profiles = {}
    for name in ALL_PROFILES:
        preserved = legacy_existing & sources[name]
        profiles[name] = {
            "source_paths_selected": len(sources[name]),
            "selected_source_paths_not_tracked": len(sources[name] - tracked),
            "legacy_source_paths_preserved": len(preserved),
            "legacy_existing_source_paths_omitted": len(legacy_existing - sources[name]),
            "selected_sources_not_in_legacy_catalog": len(sources[name] - legacy),
            "legacy_root_report_paths_preserved": len(parser.root_paths & roots & tracked),
            "legacy_existing_root_report_paths_omitted": len((parser.root_paths & tracked) - roots),
            "selected_snapshot_paths": len(snapshots[name]),
            "selected_snapshot_paths_not_tracked": len(snapshots[name] - tracked_snapshots),
            "tracked_snapshot_paths_omitted": len(tracked_snapshots - snapshots[name]),
            "root_report_behavior_equivalence_verified": False,
            "legacy_http_availability_verified": False,
            "complete_snapshots_api_restored": False,
        }
    return {
        "legacy_catalog_unique_source_paths": len(legacy),
        "legacy_source_paths_not_tracked": len(legacy - tracked),
        "legacy_invalid_source_links": parser.invalid_source_links,
        "legacy_catalog_unique_root_report_paths": len(parser.root_paths),
        "legacy_root_report_paths_not_tracked": len(parser.root_paths - tracked),
        "tracked_source_html_paths": sum(p.startswith("emails/") and p.endswith(".html") for p in tracked),
        "tracked_snapshot_json_paths": len(tracked_snapshots),
        "profiles": profiles,
        "complete": all(not p["selected_source_paths_not_tracked"]
                        and not p["selected_snapshot_paths_not_tracked"] for p in profiles.values()),
    }


class SourceFeatures(HTMLParser):
    """Conservative HTMLParser feature inventory, never a browser/sanitizer."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.counts = Counter()
        self.style_depth = 0
        self.style_chunks = []

    def css(self, value):
        if CSS_REFERENCE.search(value):
            self.counts["css_reference_or_active_construct"] += 1

    def url(self, tag, attr, value):
        trimmed = value.strip()
        if not trimmed or trimmed.startswith("#"):
            return
        compact = SCHEME_CONTROLS.sub("", trimmed)
        lower = compact.lower()
        if lower.startswith(("javascript:", "vbscript:")):
            self.counts["script_scheme_url"] += 1
            return
        if lower.startswith(("data:", "blob:", "file:")):
            self.counts["special_scheme_url"] += 1
            return
        try:
            parsed = urlsplit(compact)
        except ValueError:
            self.counts["unparsed_url"] += 1
            return
        navigation = tag in ("a", "area") and attr == "href"
        if parsed.scheme or parsed.netloc or lower.startswith("//"):
            key = "external_navigation_reference" if navigation else "external_resource_or_action_reference"
        else:
            key = "local_navigation_reference" if navigation else "local_resource_or_action_reference"
        self.counts[key] += 1

    def handle_starttag(self, tag, attrs):
        if tag in ACTIVE_TAGS:
            self.counts["tag_" + tag] += 1
        if tag == "style":
            self.style_depth += 1
        if tag == "meta" and (dict(attrs).get("http-equiv") or "").strip().lower() == "refresh":
            self.counts["meta_refresh"] += 1
        for key, value in attrs:
            if key.startswith("on"):
                self.counts["event_handler_attribute"] += 1
            if key == "srcdoc":
                self.counts["embedded_document_attribute"] += 1
            if key in ("srcset", "imagesrcset"):
                self.counts["multi_resource_attribute"] += 1
            if isinstance(value, str):
                if key in URL_ATTRS:
                    self.url(tag, key, value)
                if key == "style":
                    self.css(value)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_data(self, data):
        if self.style_depth:
            self.style_chunks.append(data)

    def handle_endtag(self, tag):
        if tag == "style" and self.style_depth:
            self.css("".join(self.style_chunks))
            self.style_chunks.clear()
            self.style_depth -= 1

    def handle_comment(self, data):
        if re.search(r"\[\s*(?:if\b|endif\b)", data, re.I):
            self.counts["conditional_comment"] += 1

    def finish(self):
        self.close()
        if self.style_depth:
            self.css("".join(self.style_chunks))
            self.counts["unclosed_style"] += 1
            self.style_chunks.clear()
        return self.counts


def inspect_source(masked):
    parser = SourceFeatures()
    parser.feed(masked.decode("utf-8", errors="strict"))
    return parser.finish()


def audit_sources(root, index, records):
    sources, _, expected = selected_paths(index, records)
    aggregates = {name: Counter() for name in ALL_PROFILES}
    feature_files = {name: Counter() for name in ALL_PROFILES}
    feature_counts = {name: Counter() for name in ALL_PROFILES}
    errors = {name: Counter() for name in ALL_PROFILES}
    for relative, digest in sorted(expected.items()):
        names = [name for name in ALL_PROFILES if relative in sources[name]]
        try:
            path = strict_path(root, relative)
            require(path.is_file(), "source_missing")
            raw = path.read_bytes()
            require(digest in source_hashes(raw), "source_hash_mismatch")
            masked = mask_html(raw)
            counts = inspect_source(masked)
        except ProjectionError as error:
            for name in names:
                errors[name][str(error)] += 1
            continue
        except (OSError, ValueError, TypeError, UnicodeError):
            for name in names:
                errors[name]["unreadable_or_uninspectable_source"] += 1
            continue
        for name in names:
            aggregates[name]["scanned"] += 1
            aggregates[name]["bytes"] += len(masked)
            aggregates[name]["masked"] += int(masked != raw)
            aggregates[name]["with_features"] += int(bool(counts))
            feature_files[name].update(counts.keys())
            feature_counts[name].update(counts)
    result = {}
    for name in ALL_PROFILES:
        count = aggregates[name]
        result[name] = {
            "expected_files": len(sources[name]),
            "files_scanned": count["scanned"],
            "masked_bytes_scanned": count["bytes"],
            "files_changed_by_known_identifier_masking": count["masked"],
            "files_with_review_features": count["with_features"],
            "files_by_feature": dict(feature_files[name]),
            "occurrences_by_feature": dict(feature_counts[name]),
            "errors": dict(errors[name]),
            "complete": count["scanned"] == len(sources[name]) and not errors[name],
            "source_execution_or_sanitization_verified": False,
        }
    return result


def tracked_paths(root):
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=root, stderr=subprocess.DEVNULL)
    return {part.decode("utf-8") for part in raw.split(b"\0") if part}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--source-patterns", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        index, records = selected_records(root)
        if args.source_patterns:
            _, _, expected = selected_paths(index, records)
            print("\n".join("/" + path for path in sorted(expected)))
            return 0
        routes = route_impact(index, records, tracked_paths(root),
                              strict_path(root, "relatorios.html").read_text(encoding="utf-8"))
        sources = audit_sources(root, index, records)
        result = {
            "scope": "read_only_migration_impact_and_static_source_features",
            "deployment_authorized": False,
            "documents_written_or_executed": False,
            "routes": routes,
            "source_features": sources,
            "ok": routes["complete"] and all(p["complete"] for p in sources.values()),
            "limitations": [
                "Tracked paths are not evidence of live HTTP availability or client usage.",
                "Snapshot inventory counts all tracked JSONs under data/snapshots, including legacy files.",
                "Static HTMLParser feature inventory is not a sanitizer or browser-equivalent parser.",
                "Findings are not proven vulnerabilities; absence is not proof of safety.",
                "Only current and selected historical sources, with known identifier masking, are scanned.",
                "No source HTML, external resource, URL or script is executed or requested.",
                "No assessment of complete privacy, print or download compatibility, or Git history.",
            ],
        }
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.CalledProcessError):
        result = {"scope": "read_only_migration_impact_and_static_source_features",
                  "deployment_authorized": False, "ok": False, "error": "invalid_or_unreadable_input"}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
