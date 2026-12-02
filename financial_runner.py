"""Run financial ingestion/rebuild with a bounded regeneration on main races.

Only a disposable GitHub Actions checkout of main may be reset. Never force
push, merge or rebase a generated financial patch. No retry for arbitrary
validation, credential, connectivity, disk or parser failures.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from git_utils import RETRY_EXIT_CODE

MAX_ATTEMPTS = 2


def check_runner(root):
    workspace = os.environ.get("GITHUB_WORKSPACE")
    if os.environ.get("GITHUB_ACTIONS") != "true" or not workspace:
        raise RuntimeError("financial_runner requires a disposable GitHub Actions workspace")
    if Path(workspace).resolve() != root.resolve():
        raise RuntimeError("financial_runner must run in the repository workspace root")
    branch = subprocess.check_output(
        ["git", "symbolic-ref", "--short", "HEAD"], cwd=root, text=True
    ).strip()
    if branch != "main":
        raise RuntimeError("financial_runner requires branch main")


def refresh_checkout(root):
    check_runner(root)
    subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", "refs/heads/main"],
                   cwd=root, check=True)
    # Local ephemeral runner only. The previous push was rejected; IMAP
    # messages are still unread. Rebuild using the newest code AND data.
    subprocess.run(["git", "reset", "--hard", "FETCH_HEAD"], cwd=root, check=True)
    subprocess.run(["git", "clean", "-fd", "--", "emails", "data"], cwd=root, check=True)


def commands_for(mode):
    tests = [[sys.executable, "-m", "unittest", "discover", "-s", "tests"]]
    if mode == "collect":
        return tests + [[sys.executable, "validate_baseline.py"], [sys.executable, "main.py"]]
    if mode == "rebuild":
        return tests + [["node", "tests/test_financial_numbers.js"],
                        [sys.executable, "rebuild_financial.py"]]
    raise ValueError("Unknown financial operation")


def run_attempt(mode, root):
    commands = commands_for(mode)
    for index, command in enumerate(commands):
        result = subprocess.run(command, cwd=root, check=False)
        if result.returncode:
            # Only the publication entrypoint may signal a main race.
            if result.returncode == RETRY_EXIT_CODE and index != len(commands) - 1:
                return 1
            return result.returncode
    return 0


def run(mode, root, attempts=MAX_ATTEMPTS):
    if not 1 <= attempts <= MAX_ATTEMPTS:
        raise ValueError("invalid retry count")
    check_runner(root)
    for attempt in range(attempts):
        print(f"Financial operation {mode}: attempt {attempt + 1}/{attempts}", flush=True)
        code = run_attempt(mode, root)
        if code != RETRY_EXIT_CODE or attempt + 1 == attempts:
            return code
        print("Remote main advanced. Restarting from the current main, without reusing generated files.", flush=True)
        refresh_checkout(root)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("collect", "rebuild"))
    args = parser.parse_args()
    return run(args.mode, Path.cwd().resolve())


if __name__ == "__main__":
    raise SystemExit(main())
