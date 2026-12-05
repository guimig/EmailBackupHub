"""Disposable, in-memory projection of masked source tables into passive HTML.

Never executes or writes source or projected documents. A limited projection,
not a sanitizer, browser-equivalence proof, or permission to publish.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from audit_migration_readiness import ALL_PROFILES, selected_paths
from historical_publication_pilot import ProjectionError, require, selected_records, strict_path
from privacy_redaction import identifier_counts
from publication_candidate import mask_html, source_hashes

REFUSED = frozenset({"script", "iframe", "frame", "frameset", "object", "embed",
                     "applet", "form", "base", "svg", "math", "portal", "template",
                     "noscript", "input", "button", "textarea", "select", "xmp",
                     "plaintext"})
CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; object-src 'none'"
PREFIX = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
          '<meta http-equiv="Content-Security-Policy" content="' + CSP + '">'
          '<meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>Projecao passiva de tabelas - piloto</title>'
          '<style>body{font-family:system-ui,sans-serif;margin:1rem}'
          'table{border-collapse:collapse;margin:1rem 0}'
          'td,th{border:1px solid;padding:.3rem;white-space:pre-wrap;vertical-align:top}'
          'main{overflow-x:auto}th{text-align:start}</style></head><body><main>'
          '<h1>Projecao passiva de tabelas - piloto</h1>'
          '<p>Somente celulas das tabelas; formato e contexto externos nao reproduzidos.</p>')
SUFFIX = "</main></body></html>"


class Unsupported(ValueError):
    """Fixed classification, never contains source content."""


@dataclass(frozen=True)
class Cell:
    tag: str
    colspan: int
    rowspan: int
    text: str


def span(attrs, key, upper):
    values = [v for k, v in attrs if k == key]
    if not values:
        return 1
    if len(values) != 1 or not isinstance(values[0], str):
        raise Unsupported("invalid_cell_span")
    value = values[0].strip()
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= upper:
        # rowspan=0 depends on row-group semantics, not represented here.
        raise Unsupported("invalid_or_group_relative_cell_span")
    return int(value)


class TableModel(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = self.row = self.cell = None
        self.style = False
        self.counts = Counter()

    def close_cell(self, implicit=False):
        if self.cell is not None:
            tag, colspan, rowspan, chunks = self.cell
            self.row.append(Cell(tag, colspan, rowspan, "".join(chunks)))
            self.cell = None
            self.counts["implicit_cell_closures"] += int(implicit)

    def close_row(self, implicit=False):
        self.close_cell(implicit=True)
        if self.row is not None:
            self.table.append(tuple(self.row))
            self.row = None
            self.counts["implicit_row_closures"] += int(implicit)

    def handle_starttag(self, tag, attrs):
        if (tag in REFUSED or any(k.startswith("on") or k == "srcdoc" for k, _ in attrs)
                or (tag == "meta" and (dict(attrs).get("http-equiv") or "").strip().lower() == "refresh")):
            raise Unsupported("active_or_ambiguous_source_markup")
        if tag == "style":
            if self.style:
                raise Unsupported("unbalanced_style")
            self.style = True
        elif tag == "table":
            if self.table is not None:
                raise Unsupported("nested_tables")
            self.table = []
        elif tag == "tr":
            if self.table is None:
                raise Unsupported("row_outside_table")
            self.close_row(implicit=True)
            self.row = []
        elif tag in ("td", "th"):
            if self.row is None:
                raise Unsupported("cell_outside_row")
            self.close_cell(implicit=True)
            self.cell = (tag, span(attrs, "colspan", 1000), span(attrs, "rowspan", 65534), [])
        elif tag == "br" and self.cell is not None:
            self.cell[3].append("\n")
        elif tag in ("thead", "tbody", "tfoot", "col", "colgroup"):
            self.counts["group_or_column_markup_not_reproduced"] += 1
        elif tag not in ("html", "head", "body", "meta", "title"):
            self.counts["other_markup_not_reproduced"] += 1

    def handle_startendtag(self, tag, attrs):
        if tag in ("table", "tr", "td", "th", "style"):
            raise Unsupported("self_closed_structural_element")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "style":
            if not self.style:
                raise Unsupported("unbalanced_style")
            self.style = False
        elif tag in ("td", "th"):
            if self.cell is None or self.cell[0] != tag:
                raise Unsupported("unmatched_cell_end")
            self.close_cell()
        elif tag == "tr":
            if self.row is None:
                raise Unsupported("unmatched_row_end")
            self.close_row()
        elif tag == "table":
            if self.table is None:
                raise Unsupported("unmatched_table_end")
            self.close_row(implicit=True)
            self.tables.append(tuple(self.table))
            self.table = None

    def handle_data(self, data):
        if self.style:
            return
        if "\x00" in data:
            raise Unsupported("null_character")
        if self.cell is not None:
            self.cell[3].append(data)
        else:
            self.counts["outside_cell_nonwhitespace_chars"] += sum(not ch.isspace() for ch in data)

    def finish(self):
        self.close()
        if self.table is not None or self.style:
            raise Unsupported("unclosed_structural_element")
        if not any(row for table in self.tables for row in table):
            raise Unsupported("no_table_cells")
        return tuple(self.tables), dict(self.counts)


def parse_tables(text):
    parser = TableModel()
    parser.feed(text)
    return parser.finish()


def render_tables(tables):
    # No source tag, attribute value, URL, CSS, or raw HTML is interpolated.
    # Cell.tag and spans are typed and bounded by TableModel; data is escaped.
    parts = [PREFIX]
    for table in tables:
        parts.append("<table>")
        for row in table:
            parts.append("<tr>")
            for cell in row:
                parts.extend((f'<{cell.tag} colspan="{cell.colspan}" rowspan="{cell.rowspan}">',
                              html.escape(cell.text, quote=True), f"</{cell.tag}>"))
            parts.append("</tr>")
        parts.append("</table>")
    parts.append(SUFFIX)
    return "".join(parts)


def project(masked):
    tables, counts = parse_tables(masked.decode("utf-8", errors="strict"))
    for table in tables:
        # Also detects known identifiers exposed when inline markup is removed.
        joined = " ".join(cell.text for row in table for cell in row)
        if any(identifier_counts(joined).values()):
            raise Unsupported("known_identifier_in_projected_text")
    output = render_tables(tables)
    recovered, _ = parse_tables(output)
    require(recovered == tables, "projection_roundtrip_mismatch")
    return output, {
        **counts, "tables": len(tables),
        "rows": sum(len(t) for t in tables),
        "cells": sum(len(r) for t in tables for r in t),
        "projected_utf8_bytes": len(output.encode("utf-8")),
    }


def audit(root, index, records):
    sources, _, expected = selected_paths(index, records)
    totals = {name: Counter() for name in ALL_PROFILES}
    unsupported = {name: Counter() for name in ALL_PROFILES}
    errors = {name: Counter() for name in ALL_PROFILES}
    for relative, digest in sorted(expected.items()):
        names = [name for name in ALL_PROFILES if relative in sources[name]]
        for name in names:
            totals[name]["attempted"] += 1
        try:
            path = strict_path(root, relative)
            require(path.is_file(), "source_missing")
            raw = path.read_bytes()
            require(digest in source_hashes(raw), "source_hash_mismatch")
            masked = mask_html(raw)
            _, counts = project(masked)
        except Unsupported as exc:
            for name in names:
                unsupported[name][str(exc)] += 1
            continue
        except (ProjectionError, OSError, ValueError, TypeError, UnicodeError):
            for name in names:
                errors[name]["unverified_or_unreadable_projection"] += 1
            continue
        for name in names:
            totals[name].update(counts)
            totals[name]["roundtrip_verified"] += 1
            totals[name]["masked_input_bytes"] += len(masked)
            totals[name]["documents_with_outside_cell_text"] += int(bool(counts.get("outside_cell_nonwhitespace_chars")))
            totals[name]["documents_with_implicit_closures"] += int(bool(
                counts.get("implicit_cell_closures") or counts.get("implicit_row_closures")))
    profiles = {}
    for name in ALL_PROFILES:
        count = totals[name]
        failed = sum(unsupported[name].values())
        profiles[name] = {
            "expected_files": len(sources[name]), **count,
            "unsupported": dict(unsupported[name]), "errors": dict(errors[name]),
            "assessment_complete": count["attempted"] == len(sources[name])
                and count["roundtrip_verified"] + failed == len(sources[name]) and not errors[name],
            "all_sources_projectable": count["roundtrip_verified"] == len(sources[name]),
            "browser_or_financial_semantic_equivalence_verified": False,
        }
    return profiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        index, records = selected_records(root)
        profiles = audit(root, index, records)
        result = {"scope": "in_memory_passive_table_projection_pilot",
                  "deployment_authorized": False, "documents_written_or_executed": False,
                  "complete_privacy_or_print_equivalence_verified": False,
                  "profiles": profiles,
                  "ok": all(p["assessment_complete"] for p in profiles.values())}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        result = {"scope": "in_memory_passive_table_projection_pilot", "ok": False,
                  "deployment_authorized": False, "error": "invalid_or_unreadable_input"}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
