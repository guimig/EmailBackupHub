"""Regenerate and validate financial artifacts before publishing to main."""
import subprocess
import sys

from catalog_observation import capture_catalog, emit_catalog_change
from data_generator import DATA_DIR, generate_data_files
from git_utils import RETRY_EXIT_CODE, RemoteMainAdvanced, commit_changes


def main():
    index_path = DATA_DIR / "index.json"
    previous_catalog = capture_catalog(index_path)
    generate_data_files()
    subprocess.run([sys.executable, "validate_baseline.py"], check=True)
    subprocess.run([sys.executable, "validate_data.py", "--strict"], check=True)
    emit_catalog_change(previous_catalog, index_path)
    try:
        commit_changes()
    except RemoteMainAdvanced:
        print("main avancou; a reconstrucao deve ser repetida a partir da nova revisao.")
        return RETRY_EXIT_CODE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
