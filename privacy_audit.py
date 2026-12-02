"""Read-only inventory of potential personal identifiers in public artifacts.

Output contains counts and relative paths only, never identifiers or excerpts.
The scope is the current tree, not deleted Git objects, branches, or history.
"""
import argparse
import html
import json
import re
from pathlib import Path

from privacy_redaction import identifier_counts, mask_personal_identifiers

UID_FIELD = re.compile(r'"fonte_email_uid"\s*:\s*(?:"\d+"|\d+)(?=\s*[,}])')
UID_MAP_ENTRY = re.compile(r':\s*(?:"\d+"|\d+)(?=\s*[,}])')
KINDS = ("formatted_cpf", "labeled_cpf", "labeled_siape", "source_uid")


def artifact_paths(root):
    candidates = list(root.glob("*.html"))
    for folder in ("emails", "data", "experimentos"):
        base = root / folder
        if base.is_dir():
            candidates.extend(p for p in base.rglob("*") if p.suffix.lower() in {".html", ".json"})
    for path in sorted(set(candidates)):
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()):
            yield path


def audit_tree(root):
    root = Path(root).resolve()
    summary = {key: 0 for key in KINDS}
    findings = []
    unreadable = 0
    scanned = 0
    total_bytes = 0
    for path in artifact_paths(root):
        relative = path.relative_to(root).as_posix()
        counts = {key: 0 for key in KINDS}
        try:
            size = path.stat().st_size
            with path.open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    text = html.unescape(line) if path.suffix.lower() == ".html" else line
                    for key, value in identifier_counts(text).items():
                        counts[key] += value
                    if path.suffix.lower() == ".json":
                        rule = UID_MAP_ENTRY if relative == "data/source-map.json" else UID_FIELD
                        counts["source_uid"] += sum(1 for _ in rule.finditer(line))
            scanned += 1
            total_bytes += size
        except OSError:
            unreadable += 1
            continue
        if any(counts.values()):
            findings.append({"path": mask_personal_identifiers(relative), "counts": counts})
            for key, value in counts.items():
                summary[key] += value
    return {"scope": "current_tree_only", "scanned_files": scanned,
            "scanned_bytes": total_bytes, "unreadable_files": unreadable,
            "files_with_findings": len(findings), "occurrences": summary,
            "findings": findings,
            "limitations": ["counts are occurrences, not distinct people",
                            "no split-markup, unlabeled digit, general personal-name, or Git-history audit",
                            "SIAPE findings are contextual candidates; verify before migration"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_tree(args.root)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "findings"}, ensure_ascii=False))
    return 1 if result["unreadable_files"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
