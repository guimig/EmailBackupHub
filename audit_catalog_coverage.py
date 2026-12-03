"""Read-only catalog coverage diagnostics; missing definitions are warnings."""
import argparse
import json
from pathlib import Path
import re

from report_definitions import REPORT_DEFINITIONS

SLUG = re.compile(r"[\w-]+", re.UNICODE)


def catalog_slugs(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("reports"), list):
        raise ValueError("invalid catalog")
    slugs = set()
    for item in payload["reports"]:
        slug = item.get("slug") if isinstance(item, dict) else None
        if not isinstance(slug, str) or not SLUG.fullmatch(slug) or slug in slugs:
            raise ValueError("invalid catalog entry")
        slugs.add(slug)
    return slugs


def audit_catalog(current, definitions, previous=None):
    current_slugs = catalog_slugs(current)
    known = set(definitions)
    missing = known - current_slugs
    grouped = {"historical": [], "recurring": [], "unspecified": []}
    for slug in sorted(missing):
        periodicity = definitions[slug].get("periodicidade")
        category = ("historical" if periodicity == "historico" else
                    "recurring" if periodicity in ("diaria", "mensal") else "unspecified")
        grouped[category].append(slug)
    baseline = None
    if previous is not None:
        previous_slugs = catalog_slugs(previous)
        disappeared = previous_slugs - current_slugs
        baseline = {
            "previous_count": len(previous_slugs),
            "disappeared_known": sorted(disappeared & known),
            "disappeared_unregistered_count": len(disappeared - known),
            "new_count": len(current_slugs - previous_slugs),
        }
    return {
        "scope": "catalog_coverage",
        "catalog_count": len(current_slugs),
        "defined_count": len(known),
        "defined_present": len(known & current_slugs),
        "unregistered_present_count": len(current_slugs - known),
        "missing_defined": grouped,
        "missing_defined_count": len(missing),
        "baseline": baseline,
        "has_warnings": bool(missing or (baseline is not None and
                             (baseline["disappeared_known"] or baseline["disappeared_unregistered_count"]))),
    }


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--previous-index", type=Path)
    args = parser.parse_args(argv)
    try:
        current = read_json(args.root / "data/index.json")
        previous = read_json(args.previous_index) if args.previous_index is not None else None
        if args.previous_index is not None and previous is None:
            raise ValueError("invalid baseline")
        result = audit_catalog(current, REPORT_DEFINITIONS, previous)
    except (OSError, ValueError, TypeError):
        print(json.dumps({"scope": "catalog_coverage", "error": "invalid_input"}))
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
