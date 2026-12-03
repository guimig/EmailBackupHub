"""Read-only replay of RAP positions with incomplete metrics; no values in output."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
import math
from pathlib import Path
import re

from bs4 import BeautifulSoup

from audit_history_coverage import iso_date, snapshot_location
from data_generator import classify_row, full_report_document, pick_table, series_item
from privacy_redaction import mask_personal_identifiers
from publication_candidate import source_hashes
from publication_contract import safe_artifact_path
from rap_metrics import REQUIRED_RAP_METRICS, rap_total_candidates

SLUG = "restos-a-pagar-rap"
HASH = re.compile(r"[a-f0-9]{64}")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def read(root, relative):
    path = safe_artifact_path(root, relative)
    require(path is not None, "unsafe_path")
    doc = json.loads(path.read_bytes())
    require(isinstance(doc, dict), "invalid_object")
    return doc


def available(point, metric):
    value = (point.get("metrics") or {}).get(metric)
    meta = (point.get("metrics_meta") or {}).get(metric) or {}
    return (type(value) in (int, float) and math.isfinite(value)
            and meta.get("status") == "ok" and bool(meta.get("source") or meta.get("method")))


def incomplete(point):
    return ((point.get("metrics_quality") or {}).get("ok") is False
            or not all(available(point, metric) for metric in REQUIRED_RAP_METRICS))


def select(root):
    root = Path(root).resolve()
    plan = read(root, "data/retention-plan.json")
    cache = read(root, "data/cache-index.json")
    series = read(root, f"data/series/{SLUG}.json")
    require(series.get("slug") == SLUG and isinstance(series.get("series"), list), "invalid_series")
    cutoff = iso_date(series.get("series_min_date"))
    require(cutoff is not None, "invalid_cutoff")
    reports = [v for v in plan["reports"] if v["slug"] == SLUG]
    require(len(reports) == 1 and isinstance(reports[0]["retained"], list), "invalid_plan")
    retained = reports[0]["retained"]
    require(reports[0]["retained_files"] == len(retained), "plan_count")
    selected, seen, snapshot_seen, published = [], set(), set(), Counter()
    for item in retained:
        date = iso_date(item.get("date_iso"))
        path = item.get("path")
        require(date is not None and path == f"emails/{SLUG}/{SLUG}_{date.strftime('%d-%m-%Y')}.html"
                and path not in seen and safe_artifact_path(root, path) is not None, "invalid_source_identity")
        seen.add(path)
        entry = cache.get(path)
        require(isinstance(entry, dict) and entry.get("date_iso") == date.isoformat()
                and entry.get("slug") == SLUG and isinstance(entry.get("content_hash"), str)
                and HASH.fullmatch(entry["content_hash"]), "invalid_cache_identity")
        location = snapshot_location(root, entry.get("snapshot_path"), SLUG, date)
        require(location is not None, "invalid_snapshot_path")
        snapshot, prefix = location
        require(snapshot not in snapshot_seen, "duplicate_snapshot")
        snapshot_seen.add(snapshot)
        doc = read(root, snapshot.relative_to(root).as_posix())
        digest = (doc.get("metadata") or {}).get("hash_conteudo")
        require(doc.get("slug") == SLUG and doc.get("date_iso") == date.isoformat()
                and doc.get("html_path") == path and isinstance(digest, str) and HASH.fullmatch(digest)
                and digest.startswith(prefix) and isinstance(doc.get("totals"), list)
                and isinstance(doc.get("rows"), list), "snapshot_identity")
        point = series_item(doc)
        if date >= cutoff:
            published[(point["date_iso"], digest)] += 1
        if incomplete(point):
            selected.append((date, path, entry["content_hash"], digest, doc, point))
    require(published == Counter((p["date_iso"], p["hash_conteudo"]) for p in series["series"])
            and len(retained) - sum(published.values()) == series.get("omitted_before_min_date"), "series_coverage")
    return len(retained), selected


def candidate_counts(doc):
    # Production candidate quality labels only. Never include a candidate's
    # amount, column name, label, source row or other text.
    candidates = rap_total_candidates(doc)
    return {metric: {
        "eligible_numeric_candidates": sum(item["metric"] == metric for item in candidates),
        "accepted_quality_candidates": sum(item["metric"] == metric and item["quality"] == "candidato"
                                          for item in candidates),
        "rejected_low_candidates": sum(item["metric"] == metric and item["quality"] == "suspeito_baixo"
                                       for item in candidates),
    } for metric in REQUIRED_RAP_METRICS}


def compare_point(before, after):
    old_missing = [key for key in REQUIRED_RAP_METRICS if not available(before, key)]
    new_missing = [key for key in REQUIRED_RAP_METRICS if not available(after, key)]
    return {
        "unavailable_before": len(old_missing),
        "unavailable_after": len(new_missing),
        "newly_available": len(set(old_missing) - set(new_missing)),
        "newly_unavailable": len(set(new_missing) - set(old_missing)),
        "existing_values_changed": sum(before["metrics"][k] != after["metrics"][k]
                                       for k in REQUIRED_RAP_METRICS
                                       if available(before, k) and available(after, k)),
        "quality_incomplete_after": incomplete(after),
    }


def audit(root):
    root = Path(root).resolve()
    total, selected = select(root)
    results, counts = [], Counter()
    for date, relative, raw_hash, digest, snapshot, point in selected:
        path = safe_artifact_path(root, relative)
        require(path is not None and path.is_file(), "missing_source")
        raw = path.read_bytes()
        hashes = source_hashes(raw)
        require(raw_hash in hashes and digest in hashes, "source_revision_mismatch")
        now = dt.datetime.combine(date, dt.time(), tzinfo=dt.timezone.utc)
        replay = full_report_document(path, {}, now)
        require(replay.get("slug") == SLUG and replay.get("date_iso") == date.isoformat()
                and replay.get("metadata", {}).get("hash_conteudo") == digest, "replayed_identity")
        soup = BeautifulSoup(mask_personal_identifiers(raw.decode("utf-8")), "html.parser")
        grid = pick_table(soup)
        selected_total_labels = sum(classify_row(row) == "total" for row in grid)
        parsed_total_count = len(replay["totals"])
        comparison = compare_point(point, series_item(replay))
        record = {"date": date.isoformat(), "snapshot_rows": len(snapshot["rows"]),
                  "snapshot_totals": len(snapshot["totals"]), "replayed_rows": len(replay["rows"]),
                  "replayed_totals": parsed_total_count,
                  "recognized_total_label_rows_in_selected_grid": selected_total_labels,
                  "replayed_candidate_counts": candidate_counts(replay),
                  **comparison}
        results.append(record)
        counts["verified_sources"] += 1
        counts["snapshot_without_totals"] += not snapshot["totals"]
        counts["replay_without_totals"] += not parsed_total_count
        counts["selected_grid_without_recognized_total_labels"] += not selected_total_labels
        counts["positions_still_incomplete"] += comparison["quality_incomplete_after"]
        for key in ("newly_available", "newly_unavailable", "existing_values_changed"):
            counts[key] += comparison[key]
    return {"ok": True, "scope": "rap_history_source_replay_read_only",
            "selected_positions": total, "incomplete_positions": len(selected),
            "counts": dict(counts), "positions": results, "data_changed": False,
            "deployment_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source-patterns", action="store_true", help="emit validated paths for sparse checkout")
    args = parser.parse_args()
    try:
        if args.source_patterns:
            _, targets = select(args.root)
            for _, path, *_ in targets:
                print("/" + path)
            return 0
        result = audit(args.root)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
        result = {"ok": False, "error": "invalid_or_unreadable_rap_source"}
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
