"""Measure the optional dashboard core against real published data without writes."""
import argparse
import json
from pathlib import Path
import subprocess

from dashboard_summary import build_dashboard_core


def audit(root):
    root = Path(root).resolve()
    raw = (root / "data/dashboard-summary.json").read_bytes()
    summary = json.loads(raw)
    index = json.loads((root / "data/index.json").read_bytes())
    core = build_dashboard_core(index, summary)
    size = len(json.dumps(core, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))
    existing = sum(len(summary["reports"][slug]["series_data"]["series"]) for slug in core["reports"])
    retained = sum(len(doc["series_data"]["series"]) for doc in core["reports"].values())
    # Pass financial data through stdin only; suppress raw child output on error.
    run = subprocess.run(["node", str(root / "tests/dashboard_core_equivalence.cjs"), str(root)],
                         input=json.dumps({"full": summary, "core": core, "index": index}),
                         text=True, capture_output=True, timeout=90)
    if run.returncode != 0:
        return {"ok": False, "error": "browser_function_equivalence_failed"}
    checks = json.loads(run.stdout)
    if not isinstance(checks, dict) or checks.get("ok") is not True or type(checks.get("checks")) is not int:
        return {"ok": False, "error": "invalid_equivalence_result"}
    return {"ok": True, "scope": "dashboard_core_projection_not_deployed",
            "full_bytes": len(raw), "projected_core_bytes": size, "bytes_saved": len(raw)-size,
            "within_500kb_target": size <= 500000, "catalog_reports": len(index["reports"]),
            "core_reports": len(core["reports"]), "series_points_before": existing,
            "series_points_in_core": retained, "equivalence_checks": checks["checks"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        result = audit(args.root)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired):
        result = {"ok": False, "error": "invalid_or_unreadable_inputs"}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
