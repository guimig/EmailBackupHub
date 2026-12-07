"""E06u: offline byte-level manifest and restoration verification.

No network, upload, deletion, publication or automatic backup. Run on an
authorized full checkout and separately restored tree; keep manifest private.
CI uses synthetic fixtures only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

SCOPE = "tracked_emails_data_and_root_html_at_one_git_revision"
FORMATS = {"sha1": 40, "sha256": 64}
PREFIXES = ("emails/", "data/")


class CustodyError(ValueError):
    """Fixed diagnostic code; no paths, document contents or identifiers."""


def require(condition, code):
    if not condition:
        raise CustodyError(code)


def hex_digest(value, size):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{" + str(size) + r"}", value) is not None


def safe_relative(path):
    return (isinstance(path, str) and bool(path) and "\\" not in path
            and ":" not in path and all(ord(c) >= 32 and ord(c) != 127 for c in path)
            and all(part not in ("", ".", "..") for part in path.split("/")))


def in_scope(path):
    return path.startswith(PREFIXES) or ("/" not in path and path.endswith(".html"))


def safe_file(root, relative):
    require(safe_relative(relative) and in_scope(relative), "unsafe_manifest_path")
    path = root
    for component in relative.split("/"):
        path = path / component
        require(not path.is_symlink(), "symlink_in_custody_scope")
    require(path.is_file() and path.resolve().is_relative_to(root), "custody_file_missing_or_unsafe")
    return path


def scoped_files(root):
    root = Path(root).resolve()
    require(root.is_dir(), "custody_root_missing")
    result = set()
    for prefix in PREFIXES:
        folder = root / prefix.rstrip("/")
        require(not folder.is_symlink() and folder.is_dir(), "custody_scope_missing_or_unsafe")
        def fail(error):
            raise error
        for current, dirs, files in os.walk(folder, followlinks=False, onerror=fail):
            for name in dirs + files:
                path = Path(current) / name
                require(not path.is_symlink(), "symlink_in_custody_scope")
                if name in files:
                    relative = path.relative_to(root).as_posix()
                    safe_file(root, relative)
                    result.add(relative)
    for path in root.iterdir():
        if path.name.endswith(".html"):
            require(not path.is_symlink() and path.is_file(), "custody_file_missing_or_unsafe")
            safe_file(root, path.name)
            result.add(path.name)
    return result


def git(root, *args):
    try:
        return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        raise CustodyError("git_reference_unavailable") from None


def git_text(root, *args):
    return git(root, *args).decode("utf-8").strip()


def frozen_entries(root, expected_revision):
    require(Path(git_text(root, "rev-parse", "--show-toplevel")).resolve() == root,
            "not_checkout_root")
    object_format = git_text(root, "rev-parse", "--show-object-format")
    require(object_format in FORMATS and hex_digest(expected_revision, FORMATS[object_format]),
            "invalid_expected_revision")
    revision = git_text(root, "rev-parse", "HEAD")
    require(revision == expected_revision, "checkout_revision_mismatch")
    entries = {}
    for item in git(root, "ls-tree", "-r", "-z", "--full-tree", revision).split(b"\0"):
        if not item:
            continue
        header, raw_path = item.split(b"\t", 1)
        path = raw_path.decode("utf-8")
        if not in_scope(path):
            continue
        mode, kind, oid = header.decode("ascii").split()
        require(safe_relative(path) and path not in entries and kind == "blob"
                and mode in ("100644", "100755") and hex_digest(oid, FORMATS[object_format]),
                "unsupported_git_custody_entry")
        entries[path] = oid
    require(bool(entries) and "data/index.json" in entries
            and any(p.startswith("emails/") for p in entries)
            and any(p.startswith("data/snapshots/") for p in entries),
            "incomplete_reference_scope")
    return object_format, entries


def file_hashes(path, object_format):
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        digest = hashlib.sha256()
        blob = hashlib.new(object_format)
        blob.update(f"blob {before.st_size}\0".encode("ascii"))
        read = 0
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
            blob.update(chunk)
            read += len(chunk)
        after = os.fstat(handle.fileno())
    require(read == before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns
            and before.st_ino == after.st_ino,
            "custody_file_changed_during_read")
    return read, digest.hexdigest(), blob.hexdigest()


def build_manifest(root, expected_revision):
    root = Path(root).resolve()
    object_format, git_entries = frozen_entries(root, expected_revision)
    require(scoped_files(root) == set(git_entries), "checkout_scope_not_exact")
    entries = []
    for relative, oid in sorted(git_entries.items()):
        size, digest, blob = file_hashes(safe_file(root, relative), object_format)
        require(blob == oid, "checkout_bytes_differ_from_git_blob")
        entries.append({"path": relative, "bytes": size, "sha256": digest, "git_blob": oid})
    require(git_text(root, "rev-parse", "HEAD") == expected_revision, "checkout_revision_changed")
    require(scoped_files(root) == set(git_entries), "checkout_scope_changed")
    return {"schema_version": 1, "scope": SCOPE, "source_revision": expected_revision,
            "git_object_format": object_format, "entries": entries}


def manifest_bytes(manifest):
    return (json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def validate_manifest(manifest, expected_revision):
    require(isinstance(manifest, dict) and set(manifest) == {
        "schema_version", "scope", "source_revision", "git_object_format", "entries"}
        and type(manifest.get("schema_version")) is int and manifest["schema_version"] == 1
        and manifest["scope"] == SCOPE, "invalid_manifest_schema")
    object_format = manifest["git_object_format"]
    require(isinstance(object_format, str) and object_format in FORMATS
            and hex_digest(expected_revision, FORMATS[object_format])
            and manifest["source_revision"] == expected_revision, "manifest_revision_mismatch")
    require(isinstance(manifest["entries"], list) and bool(manifest["entries"]), "empty_manifest")
    expected = {}
    for entry in manifest["entries"]:
        require(isinstance(entry, dict) and set(entry) == {"path", "bytes", "sha256", "git_blob"},
                "invalid_manifest_entry")
        relative = entry["path"]
        require(safe_relative(relative) and in_scope(relative) and relative not in expected
                and type(entry["bytes"]) is int and entry["bytes"] >= 0
                and hex_digest(entry["sha256"], 64)
                and hex_digest(entry["git_blob"], FORMATS[object_format]), "invalid_manifest_entry")
        expected[relative] = entry
    require("data/index.json" in expected and any(p.startswith("emails/") for p in expected)
            and any(p.startswith("data/snapshots/") for p in expected),
            "incomplete_reference_scope")
    return expected


def strict_json(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_manifest_key")
        result[key] = value
    return result


def verify_restoration(root, payload, expected_manifest_sha256, expected_revision):
    root = Path(root).resolve()
    require(hex_digest(expected_manifest_sha256, 64)
            and hashlib.sha256(payload).hexdigest() == expected_manifest_sha256,
            "manifest_digest_mismatch")
    manifest = json.loads(payload, object_pairs_hook=strict_json)
    expected = validate_manifest(manifest, expected_revision)
    observed = scoped_files(root)
    require(observed == set(expected), "restored_scope_not_exact")
    total = 0
    for relative, entry in expected.items():
        size, digest, blob = file_hashes(safe_file(root, relative), manifest["git_object_format"])
        require(size == entry["bytes"] and digest == entry["sha256"]
                and blob == entry["git_blob"], "restored_file_identity_mismatch")
        total += size
    require(scoped_files(root) == set(expected), "restored_scope_changed")
    return {"scope": SCOPE, "source_revision": expected_revision,
            "manifest_sha256": expected_manifest_sha256, "verified_files": len(expected),
            "verified_bytes": total, "restored_bytes_match_manifest": True,
            "independent_custody_verified": False, "deployment_authorized": False, "ok": True}


def outside_path(root, path):
    root = Path(root).resolve()
    path = Path(path)
    require(not path.is_symlink(), "manifest_path_is_symlink")
    resolved = path.resolve()
    require(not resolved.is_relative_to(root), "manifest_must_be_outside_data_tree")
    return resolved


def write_private_manifest(path, payload):
    # Never replace an existing file. On Unix, request owner-only permissions.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("manifest", "verify"))
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    try:
        path = outside_path(args.root, args.manifest)
        if args.operation == "manifest":
            require(args.expected_manifest_sha256 is None, "unexpected_manifest_digest")
            manifest = build_manifest(args.root, args.expected_revision)
            payload = manifest_bytes(manifest)
            write_private_manifest(path, payload)
            result = {"scope": SCOPE, "source_revision": args.expected_revision,
                      "manifest_sha256": hashlib.sha256(payload).hexdigest(),
                      "manifest_files": len(manifest["entries"]),
                      "manifest_bytes_covered": sum(e["bytes"] for e in manifest["entries"]),
                      "restored_bytes_match_manifest": False,
                      "independent_custody_verified": False, "deployment_authorized": False, "ok": True}
        else:
            require(args.expected_manifest_sha256 is not None, "expected_manifest_digest_required")
            result = verify_restoration(args.root, path.read_bytes(),
                                        args.expected_manifest_sha256, args.expected_revision)
    except CustodyError as error:
        result = {"scope": SCOPE, "ok": False, "deployment_authorized": False,
                  "independent_custody_verified": False, "error": str(error)}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        result = {"scope": SCOPE, "ok": False, "deployment_authorized": False,
                  "independent_custody_verified": False, "error": "invalid_or_unreadable_custody_input"}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
