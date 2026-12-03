"""Atomic storage of the current sanitized report, without version proliferation."""
import os
from pathlib import Path
import tempfile

STORAGE_OUTCOMES = ("created", "identical", "replaced_same_filename")


def store_report_html(path, body):
    """Keep byte-identical files untouched; replace changed bytes atomically.

    The return value describes a storage operation, not the accounting validity
    or chronological precedence of the incoming report.
    """
    path = Path(path)
    payload = body.encode("utf-8")
    try:
        previous = path.read_bytes()
    except FileNotFoundError:
        previous = None
    if previous == payload:
        return "identical"

    temporary = None
    try:
        # Same directory/filesystem is required for atomic os.replace.
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".report-", suffix=".tmp", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return "created" if previous is None else "replaced_same_filename"
