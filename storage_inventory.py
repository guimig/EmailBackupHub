"""Read-only size inventory of the tracked checkout, excluding Git history."""
import argparse
import json
import subprocess
from pathlib import Path


def category(name):
    if name.startswith("emails/"):
        return "source_html"
    if name.startswith("data/snapshots/"):
        return "snapshots"
    if name.startswith("data/reports/"):
        return "current_reports"
    if name.startswith("data/series/"):
        return "series"
    if name.startswith("data/"):
        return "other_generated_data"
    if name.startswith("assets/"):
        return "frontend_assets"
    if name.startswith("experimentos/"):
        return "experiments"
    if "/" not in name and name.endswith(".html"):
        return "root_html"
    return "source_tests_docs_other"


def inventory_paths(root, names):
    root = Path(root).resolve()
    groups = {}
    sizes = []
    missing = 0
    unsafe = 0
    for name in sorted(set(names)):
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            unsafe += 1
            continue
        try:
            if not path.is_file():
                missing += 1
                continue
            size = path.stat().st_size
        except OSError:
            missing += 1
            continue
        bucket = groups.setdefault(category(name), {"files": 0, "bytes": 0})
        bucket["files"] += 1
        bucket["bytes"] += size
        sizes.append({"path": name, "bytes": size})
    return {"scope": "tracked_worktree_not_git_history_or_pages_artifact",
            "files": len(sizes), "bytes": sum(item["bytes"] for item in sizes),
            "missing_files": missing, "unsafe_paths": unsafe,
            "groups": groups,
            "largest": sorted(sizes, key=lambda item: (-item["bytes"], item["path"]))[:25]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    result = inventory_paths(root, [item.decode("utf-8", errors="replace") for item in raw.split(b"\0") if item])
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "largest"}, ensure_ascii=False))
    return 1 if result["missing_files"] or result["unsafe_paths"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
