"""Measure selective historical publication without writing historical files.

Only the operational baseline is built in temporary storage. Historical source
HTML and JSON snapshots are checked and transformed in memory, one pair at a
time. The output is counts and sizes, never a publishable historical package.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json
from pathlib import Path
import tempfile

from exercise_context import exercise_reference
from privacy_audit import UID_FIELD
from privacy_redaction import identifier_counts
from publication_candidate import (
    BUDGET, HEX, SLUG, catalog, checked_path, finance_signature, mask_html,
    prepare_access_variant, prepare_candidate, read_json, redact_json, source_hashes,
)

MONTHLY = frozenset({"monthly_close"})
BOUNDARY = MONTHLY | {"year_end_provisional", "year_open_provisional"}
PROFILES = {"monthly": MONTHLY, "monthly_and_year_boundaries": BOUNDARY}
WEEKLY_PROFILE = "monthly_year_boundaries_and_weekly"
FULL_RETENTION_PROFILE = "all_retained_positions"
RECENT_PROFILE = "weekly_and_recent_14d"
RECENT_WINDOW_DAYS = 14
ALL_REASONS = BOUNDARY | {"weekly", "recent_daily", "latest"}
MEASUREMENT_PROFILES = {**PROFILES, WEEKLY_PROFILE: BOUNDARY | {"weekly"},
                        FULL_RETENTION_PROFILE: ALL_REASONS, RECENT_PROFILE: ALL_REASONS}
EXPLORATORY_PROFILES = frozenset({WEEKLY_PROFILE, FULL_RETENTION_PROFILE, RECENT_PROFILE})


class ProjectionError(ValueError):
    """Fixed diagnostic code only; never disclose file names or data."""


def require(condition, code):
    if not condition:
        raise ProjectionError(code)


def civil(value):
    try:
        result = date.fromisoformat(value)
        require(result.isoformat() == value, "invalid_civil_date")
        return result
    except (ValueError, TypeError):
        raise ProjectionError("invalid_civil_date") from None


def valid_generation(value):
    if not isinstance(value, str) or "T" not in value:
        return False
    try:
        return datetime.fromisoformat(value).utcoffset() is not None
    except ValueError:
        return False


def verify_series_selection(root, slug, identities, latest):
    """The generator independently versions index and retention plan.

    Match the full published extraction identity multiset inside its horizon;
    before the horizon only the omission count is published. Older selected
    pairs still undergo the separate source and snapshot verification.
    """
    series = read_json(root, f"data/series/{slug}.json")
    require(isinstance(series, dict) and series.get("slug") == slug
            and series.get("series_date_basis") == "report_extraction"
            and isinstance(series.get("series"), list), "invalid_published_series")
    cutoff = civil(series.get("series_min_date"))
    require(cutoff >= date(2024, 1, 1), "invalid_series_cutoff")
    require(bool(identities) and max(day for day, _ in identities) == latest,
            "retention_latest_date_mismatch")
    expected = Counter((day, digest) for day, digest in identities if day >= cutoff)
    omitted = sum(day < cutoff for day, _ in identities)
    actual = Counter()
    for point in series["series"]:
        require(isinstance(point, dict), "invalid_series_identity")
        day = civil(point.get("date_iso"))
        digest = point.get("hash_conteudo")
        require(isinstance(digest, str) and HEX.fullmatch(digest),
                "invalid_series_identity")
        actual[(day, digest)] += 1
    require(actual == expected and type(series.get("omitted_before_min_date")) is int
            and series["omitted_before_min_date"] == omitted, "series_selection_mismatch")


def strict_path(root, relative):
    path = checked_path(root, relative)
    require(path.resolve() == path, "unsafe_path")
    return path


def report_dates(index):
    return {r["slug"]: r["date_iso"] for r in index["reports"]}


def in_recent_window(record, current_dates):
    require(current_dates is not None and record["slug"] in current_dates,
            "missing_recent_window_reference")
    age = (civil(current_dates[record["slug"]]) - civil(record["date_iso"])).days
    require(age >= 0, "recent_window_future_source")
    return age < RECENT_WINDOW_DAYS


def profile_includes(profile, record, *, current_dates=None, reasons=None):
    """Publication-only selection. Never modify the retention reasons."""
    if profile != RECENT_PROFILE:
        return bool((MEASUREMENT_PROFILES[profile] if reasons is None else reasons)
                    .intersection(record["reasons"]))
    return (bool(MEASUREMENT_PROFILES[WEEKLY_PROFILE].intersection(record["reasons"]))
            or record["current"] or "latest" in record["reasons"]
            or ("recent_daily" in record["reasons"] and in_recent_window(record, current_dates)))


def selected_records(root, *, include_weekly=False, include_all_retained=False,
                     include_recent_window=False):
    root = Path(root).resolve()
    index = catalog(root)
    plan = read_json(root, "data/retention-plan.json")
    cache = read_json(root, "data/cache-index.json")
    require(isinstance(plan, dict) and isinstance(cache, dict)
            and valid_generation(plan.get("generated_at"))
            and valid_generation(index["generated_at"])
            and isinstance(plan.get("reports"), list), "invalid_plan_or_cache")
    current = {r["html_path"]: r for r in index["reports"]}
    current_by_slug = {r["slug"]: r for r in index["reports"]}
    current_slugs = set(current_by_slug)
    sources, snapshots, slugs = set(), set(), set()
    records = []
    selection = (FULL_RETENTION_PROFILE if include_all_retained else RECENT_PROFILE if include_recent_window
                 else WEEKLY_PROFILE if include_weekly else "monthly_and_year_boundaries")
    current_dates = report_dates(index)
    for group in plan["reports"]:
        require(isinstance(group, dict), "invalid_plan_group")
        slug, retained = group.get("slug"), group.get("retained")
        require(isinstance(slug, str) and SLUG.fullmatch(slug)
                and slug in current_slugs and slug not in slugs
                and isinstance(retained, list)
                and group.get("retained_files") == len(retained), "invalid_plan_group")
        slugs.add(slug)
        identities = []
        for entry in retained:
            require(isinstance(entry, dict), "invalid_plan_entry")
            day = civil(entry.get("date_iso"))
            civil(entry.get("closing_date_iso"))
            source = entry.get("path")
            expected_source = f"emails/{slug}/{slug}_{day.strftime('%d-%m-%Y')}.html"
            require(source == expected_source and source not in sources, "invalid_or_duplicate_source")
            strict_path(root, source)
            sources.add(source)
            reasons = entry.get("reasons")
            require(isinstance(reasons, list) and reasons and all(isinstance(x, str) for x in reasons)
                    and len(set(reasons)) == len(reasons), "invalid_retention_reasons")
            if include_all_retained or include_recent_window:
                require(set(reasons) <= ALL_REASONS, "unknown_full_retention_reason")
            cached = cache.get(source)
            require(isinstance(cached, dict) and cached.get("slug") == slug
                    and cached.get("date_iso") == day.isoformat(), "cache_identity_mismatch")
            digest = cached.get("content_hash")
            parser = cached.get("parser_version")
            require(isinstance(digest, str) and HEX.fullmatch(digest)
                    and isinstance(parser, str) and bool(parser), "cache_hash_or_parser_invalid")
            snapshot = cached.get("snapshot_path")
            expected_snapshot = f"data/snapshots/{slug}/{day.isoformat()}-{digest[:12]}.json"
            require(snapshot == expected_snapshot and snapshot not in snapshots,
                    "invalid_or_duplicate_snapshot")
            strict_path(root, snapshot)
            snapshots.add(snapshot)
            identities.append((day, digest))
            if source in current:
                active = current[source]
                require(active["date_iso"] == day.isoformat()
                        and active["metadata"]["hash_conteudo"] == digest, "current_cache_mismatch")
            record = {"slug": slug, "date_iso": day.isoformat(),
                      "source": source, "snapshot": snapshot,
                      "digest": digest, "parser_version": parser,
                      "reasons": frozenset(reasons), "current": source in current}
            if profile_includes(selection, record, current_dates=current_dates):
                records.append(record)
        verify_series_selection(root, slug, identities, civil(current_by_slug[slug]["date_iso"]))
    require(slugs == current_slugs and set(current) <= sources, "current_retention_coverage_mismatch")
    require(len(sources) == index.get("history_count") == plan.get("summary", {}).get("retained_files"),
            "selection_count_mismatch")
    require(bool(records), "empty_historical_selection")
    if include_all_retained:
        require(len(records) == len(sources), "incomplete_full_retention_selection")
    if include_recent_window:
        require({r["source"] for r in records if r["current"]} == set(current),
                "incomplete_recent_current_selection")
    return index, records


def materialization_patterns(root, *, include_weekly=False, include_all_retained=False,
                             include_recent_window=False):
    index, records = selected_records(root, include_weekly=include_weekly,
                                      include_all_retained=include_all_retained,
                                      include_recent_window=include_recent_window)
    paths = {r["html_path"] for r in index["reports"]}
    paths.update(r["source"] for r in records)
    paths.update(r["snapshot"] for r in records)
    return ["/" + path for path in sorted(paths)]


def measure_pair(root, operational, record, *, on_verified=None):
    source = strict_path(root, record["source"])
    snapshot = strict_path(root, record["snapshot"])
    require(source.is_file(), "source_missing")
    require(snapshot.is_file(), "snapshot_missing")
    raw = source.read_bytes()
    blob_hash, normalized_hash = source_hashes(raw)
    require(record["digest"] in (blob_hash, normalized_hash), "source_hash_mismatch")
    raw_doc = snapshot.read_bytes()
    doc = json.loads(raw_doc)
    require(isinstance(doc, dict) and isinstance(doc.get("metadata"), dict)
            and doc.get("slug") == record["slug"]
            and doc.get("date_iso") == record["date_iso"]
            and doc.get("html_path") == record["source"]
            and doc.get("parser_version") == record["parser_version"]
            and doc["metadata"].get("hash_conteudo") == record["digest"]
            and all(isinstance(doc.get(key), list) for key in ("columns", "rows", "totals", "row_types")),
            "snapshot_identity_or_structure_mismatch")
    try:
        masked = mask_html(raw)
        clean = redact_json(doc)
        require(finance_signature(clean) == finance_signature(doc), "financial_signature_changed")
        # Match the operational candidate's provenance and serialization.
        import hashlib
        clean["publication_source"] = {
            "source_hash_basis": "original_html_before_publication_masking",
            "original_blob_sha256": blob_hash,
            "candidate_html_sha256": hashlib.sha256(masked).hexdigest(),
            "masked": masked != raw,
        }
        payload = json.dumps(clean, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
        require(not any(identifier_counts(payload).values()) and not UID_FIELD.search(payload),
                "snapshot_residual_identifier")
    except ProjectionError:
        raise
    except (ValueError, TypeError, UnicodeError):
        raise ProjectionError("masking_or_serialization_failed") from None
    if record["current"]:
        candidate_source = strict_path(operational, record["source"])
        require(candidate_source.is_file() and candidate_source.read_bytes() == masked,
                "current_source_not_identical_to_baseline")
    else:
        require(not strict_path(operational, record["source"]).exists(),
                "historical_source_already_in_baseline")
    require(not strict_path(operational, record["snapshot"]).exists(),
            "snapshot_already_in_baseline")
    reference = exercise_reference(doc.get("title") or doc.get("category"),
                                   civil(record["date_iso"]), doc["columns"])
    payload_bytes = payload.encode("utf-8")
    if on_verified is not None:
        sample_eligible = (not record["current"] and len(doc["rows"]) > 0
                           and doc["metadata"].get("row_count") == len(doc["rows"])
                           and doc.get("date") == civil(record["date_iso"]).strftime("%d/%m/%Y"))
        on_verified(masked, payload_bytes, reference, sample_eligible)
    return {
        "html_raw_additional": 0 if record["current"] else len(raw),
        "html_masked_additional": 0 if record["current"] else len(masked),
        "snapshot_raw": len(raw_doc),
        "snapshot_masked": len(payload_bytes),
        "additional_html_files": int(not record["current"]),
        "snapshot_files": 1,
        "html_files_with_masking": int(masked != raw),
        "snapshot_content_masked": int(redact_json(doc) != doc),
        "exercise_status": reference["status"],
    }


def measure_profiles(root, operational, records):
    root, operational = Path(root).resolve(), Path(operational).resolve()
    require(root != operational and not operational.is_relative_to(root)
            and not root.is_relative_to(operational), "baseline_not_isolated")
    paths = [p for p in operational.rglob("*") if p.is_file()]
    base_bytes = sum(p.stat().st_size for p in paths)
    require(bool(paths), "empty_operational_baseline")
    stats = {name: Counter() for name in PROFILES}
    errors = {name: Counter() for name in PROFILES}
    evidence = {name: Counter() for name in PROFILES}
    years = {name: Counter() for name in PROFILES}
    for record in records:
        names = [name for name, reasons in PROFILES.items() if reasons.intersection(record["reasons"])]
        for name in names:
            stats[name]["selected"] += 1
            stats[name]["selected_current_sources"] += int(record["current"])
            years[name][record["date_iso"][:4]] += 1
        try:
            result = measure_pair(root, operational, record)
        except ProjectionError as error:
            for name in names:
                errors[name][str(error)] += 1
            continue
        except (OSError, ValueError, TypeError, KeyError, UnicodeError):
            for name in names:
                errors[name]["unreadable_or_invalid_pair"] += 1
            continue
        for name in names:
            stats[name]["verified_pairs"] += 1
            evidence[name][result["exercise_status"]] += 1
            stats[name].update({k: v for k, v in result.items() if k != "exercise_status"})
    profiles = {}
    fields = ("selected", "selected_current_sources", "verified_pairs", "additional_html_files",
              "snapshot_files", "html_raw_additional", "html_masked_additional", "snapshot_raw",
              "snapshot_masked", "html_files_with_masking", "snapshot_content_masked")
    for name in PROFILES:
        count = stats[name]
        complete = count["selected"] > 0 and count["selected"] == count["verified_pairs"] and not errors[name]
        verified_bytes = base_bytes + count["html_masked_additional"] + count["snapshot_masked"]
        profiles[name] = {
            **{key: count[key] for key in fields},
            "selected_extraction_years": dict(sorted(years[name].items())),
            "verified_exercise_evidence": dict(evidence[name]),
            "errors": dict(errors[name]),
            "projection_complete": complete,
            "verified_subset_bytes_before_catalog": verified_bytes,
            "projected_total_before_catalog": verified_bytes if complete else None,
            "fits_1gb_before_catalog": verified_bytes <= BUDGET if complete else None,
        }
    return {
        "scope": "read_only_historical_profile_projection_not_deployed",
        "deployment_authorized": False,
        "historical_files_written": 0,
        "operational_variant_files": len(paths),
        "operational_variant_bytes": base_bytes,
        "catalog_overhead_measured": False,
        "snapshots_api_contract_restored": False,
        "historical_html_executed": False,
        "profiles": profiles,
        "limitations": [
            "Estimates include only verified HTML/snapshot pairs and the temporary operational variant.",
            "Retention reasons and closing dates are not verified accounting-period evidence.",
            "Known identifier masking is not full anonymization or financial recertification.",
            "No historical catalog, browser, compressed archive or Pages deployment is measured.",
        ],
        "ok": all(p["projection_complete"] for p in profiles.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--source-patterns", action="store_true")
    parser.add_argument("--include-weekly", action="store_true", help="Include weekly pairs in sparse materialization only")
    parser.add_argument("--include-all-retained", action="store_true", help="Materialize every retained position")
    parser.add_argument("--include-recent-window", action="store_true", help="Materialize weekly and recent-window pairs")
    args = parser.parse_args()
    if (args.include_weekly or args.include_all_retained or args.include_recent_window) and not args.source_patterns:
        parser.error("Expanded profiles require --source-patterns; use compare_passive_profiles.py for measurement")
    root = args.root.resolve()
    try:
        if args.source_patterns:
            print("\n".join(materialization_patterns(root, include_weekly=args.include_weekly,
                                                     include_all_retained=args.include_all_retained,
                                                     include_recent_window=args.include_recent_window)))
            return 0
        _, records = selected_records(root)
        with tempfile.TemporaryDirectory(prefix="ebh-historical-budget-") as temp:
            site = Path(temp) / "operational"
            variant = Path(temp) / "access"
            result = prepare_candidate(root, site)
            require(result["technical_gate_passed"], "operational_baseline_failed")
            access, _ = prepare_access_variant(site, variant)
            result = measure_profiles(root, variant, records)
            result["operational_access_pages"] = access["access_pages"]
            result["published_series_selection_verified"] = True
            result["pre_horizon_selection_verified_by_count_only"] = True
    except ProjectionError as error:
        result = {"scope": "read_only_historical_profile_projection_not_deployed",
                  "ok": False, "error": str(error), "deployment_authorized": False}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        result = {"scope": "read_only_historical_profile_projection_not_deployed",
                  "ok": False, "error": "invalid_or_unreadable_input", "deployment_authorized": False}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
