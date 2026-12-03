"""Read-only search partition projection. Never print indexed text or paths."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import re

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HASH = re.compile(r"[a-f0-9]{64}")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sizes(value):
    raw = encode(value)
    return {"bytes": len(raw), "gzip_bytes": len(gzip.compress(raw, compresslevel=6, mtime=0))}


def verified_entries(index, search):
    require(isinstance(index, dict) and isinstance(search, dict), "invalid_inputs")
    require(isinstance(index.get("schema_version"), str) and
            index["schema_version"] == search.get("schema_version"), "schema_mismatch")
    version = search.get("search_version")
    require(version in (None, "1") and index.get("search_version") in (None, "1") and
            (index.get("search_version") is None or version == index["search_version"]), "version_mismatch")
    reports, documents = index.get("reports"), search.get("documents")
    require(isinstance(reports, list) and bool(reports) and isinstance(documents, list), "invalid_lists")
    entries, by_slug = {}, {}
    for report in reports:
        slug = report.get("slug") if isinstance(report, dict) else None
        require(isinstance(slug, str) and SLUG.fullmatch(slug) and slug not in entries, "invalid_catalog")
        entries[slug] = report
    for doc in documents:
        slug = doc.get("slug") if isinstance(doc, dict) else None
        require(isinstance(slug, str) and slug in entries and slug not in by_slug, "invalid_document")
        report = entries[slug]
        require(all(isinstance(report.get(key), str) and bool(report[key]) and doc.get(key) == report[key]
                    for key in ("date_iso", "json_path", "html_path")) and isinstance(doc.get("text"), str),
                "identity_mismatch")
        digest = (report.get("metadata") or {}).get("hash_conteudo")
        require(version is None or (isinstance(digest, str) and HASH.fullmatch(digest)
                                    and doc.get("hash_conteudo") == digest), "revision_mismatch")
        by_slug[slug] = doc
    require(set(entries) == set(by_slug), "coverage_mismatch")
    return entries, by_slug


def project(index, search, original_bytes):
    entries, docs = verified_entries(index, search)
    version = search.get("search_version")
    # Model a versioned manifest plus one JSON per report. Preserve all fields
    # of each document in its shard, and preserve original document order.
    metadata = {key: value for key, value in search.items() if key != "documents"}
    manifest = {"partition_version": "1", "source": metadata, "documents": []}
    shard_sizes, restored = {}, []
    for slug, doc in docs.items():
        payload = {"partition_version": "1", "schema_version": search["schema_version"],
                   "search_version": version, "document": doc}
        encoded = encode(payload)
        shard_sizes[slug] = {"bytes": len(encoded),
                             "gzip_bytes": len(gzip.compress(encoded, compresslevel=6, mtime=0))}
        restored.append(json.loads(encoded)["document"])
        manifest["documents"].append({
            "slug": slug, "date_iso": doc["date_iso"], "json_path": doc["json_path"],
            "html_path": doc["html_path"], "hash_conteudo": doc.get("hash_conteudo"),
            "path": f"data/search-parts/{slug}.json",
        })
    require({**metadata, "documents": restored} == search, "roundtrip_mismatch")
    manifest_size = sizes(manifest)
    whole = sizes(search)
    all_slugs = list(docs)
    period = lambda s: (entries[s].get("metadata") or {}).get("periodicidade")
    exercise = lambda s: ((entries[s].get("metadata") or {}).get("exercise_reference") or {}).get("status")
    sorted_slugs = sorted(all_slugs, key=lambda s: shard_sizes[s]["bytes"])

    def scenario(slugs):
        # Assumes cold cache and manifest fetched once, not actual HTTP timing.
        return {"reports": len(slugs), "requests": 1 + len(slugs),
                "bytes": manifest_size["bytes"] + sum(shard_sizes[s]["bytes"] for s in slugs),
                "gzip_bytes": manifest_size["gzip_bytes"] + sum(shard_sizes[s]["gzip_bytes"] for s in slugs)}

    scenarios = {
        "all": scenario(all_slugs),
        "one_smallest": scenario(sorted_slugs[:1]),
        "one_median": scenario(sorted_slugs[len(sorted_slugs)//2:len(sorted_slugs)//2+1]),
        "one_largest": scenario(sorted_slugs[-1:]),
        "three_smallest": scenario(sorted_slugs[:3]),
        "three_largest": scenario(sorted_slugs[-3:]),
        "daily": scenario([s for s in all_slugs if period(s) == "diaria"]),
        "monthly": scenario([s for s in all_slugs if period(s) == "mensal"]),
        "historical": scenario([s for s in all_slugs if period(s) == "historico"]),
        "exercise_indicated": scenario([s for s in all_slugs if exercise(s) == "indicated"]),
        "exercise_not_indicated": scenario([s for s in all_slugs if exercise(s) != "indicated"]),
    }
    return {"ok": True, "scope": "read_only_partition_projection_not_deployed",
            "catalog_reports": len(all_slugs), "source_revision_bound": version == "1",
            "original_raw_bytes": original_bytes, "minified_whole": whole,
            "manifest": manifest_size, "scenarios": scenarios,
            "extra_storage_if_both_kept_bytes": scenarios["all"]["bytes"],
            "largest_three_shard_share_pct": round(sum(shard_sizes[s]["bytes"] for s in sorted_slugs[-3:]) /
                                                    max(1, scenarios["all"]["bytes"]) * 100, 2),
            "exact_roundtrip": True, "gzip_is_projection": True, "deployment_authorized": False}


def audit(root):
    root = Path(root).resolve()
    raw = (root / "data/search-index.json").read_bytes()
    return project(json.loads((root / "data/index.json").read_bytes()), json.loads(raw), len(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        result = audit(args.root)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        result = {"ok": False, "error": "invalid_or_incompatible_inputs"}
    print(json.dumps(result, sort_keys=True, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
