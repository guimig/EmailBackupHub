"""Verify public static files against the checked-out revision; never print bodies."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

SITE = "https://guimig.github.io/EmailBackupHub/"
MAX_BYTES = 16 * 1024 * 1024
CHUNK = 64 * 1024
FILES = (
    "dashboard.html",
    "assets/js/dashboard.js",
    "assets/css/dashboard.css",
    "data/index.json",
    "data/dashboard-core.json",
    "data/dashboard-summary.json",
    "data/search-index.json",
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ProbeError(ValueError):
    pass


def fingerprint(stream, max_bytes):
    digest = hashlib.sha256()
    count = 0
    while True:
        block = stream.read(CHUNK)
        if not block:
            return digest.digest(), count
        count += len(block)
        if count > max_bytes:
            raise ProbeError("body_exceeds_limit")
        digest.update(block)


def fetch_public(relative):
    if relative not in FILES:
        raise ProbeError("unexpected_endpoint")
    url = SITE + relative
    opener = build_opener(NoRedirect())
    request = Request(url, headers={"Accept-Encoding": "identity",
                                    "User-Agent": "EmailBackupHub-read-only-publication-check"})
    try:
        with opener.open(request, timeout=20) as response:
            if response.status != 200 or response.geturl() != url:
                raise ProbeError("unexpected_http_response")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ProbeError("unexpected_encoding")
            mime = response.headers.get_content_type()
            if relative.endswith(".json") and mime not in ("application/json", "text/json"):
                raise ProbeError("unexpected_json_content_type")
            return fingerprint(response, MAX_BYTES)
    except HTTPError as error:
        if error.code == 404:
            raise ProbeError("http_404") from None
        if 300 <= error.code < 400:
            raise ProbeError("redirect_not_followed") from None
        raise ProbeError("http_error") from None
    except (URLError, TimeoutError, OSError):
        raise ProbeError("network_unavailable") from None


def audit(root, fetcher=fetch_public):
    root = Path(root).resolve()
    records = []
    for relative in FILES:
        path = root / relative
        record = {"endpoint": relative}
        try:
            if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
                raise ProbeError("local_file_missing_or_unsafe")
            with path.open("rb") as stream:
                expected, local_bytes = fingerprint(stream, MAX_BYTES)
            record["expected_bytes"] = local_bytes
            actual, remote_bytes = fetcher(relative)
            record["received_bytes"] = remote_bytes
            record["status"] = "match" if (expected, local_bytes) == (actual, remote_bytes) else "content_mismatch"
        except ProbeError as error:
            record["status"] = str(error)
        except (OSError, ValueError, RuntimeError):
            record["status"] = "unreadable_file_or_response"
        records.append(record)
    matched = sum(r["status"] == "match" for r in records)
    return {"ok": matched == len(FILES), "scope": "public_http_exact_file_comparison_read_only",
            "checked": len(FILES), "matched": matched, "files": records,
            "browser_runtime_verified": False, "financial_accuracy_verified": False,
            "deployment_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = audit(args.root)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
