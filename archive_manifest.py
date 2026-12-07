"""Private local archive manifest: verify exact tracked bytes, never copy/delete.

The manifest includes paths. Keep it outside the source repository, in access-
controlled storage. CI must use synthetic fixtures only, not a real manifest.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

CHUNK = 1024 * 1024
VERSION = 1


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.DEVNULL)


def is_hex(value, length):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % length, value) is not None


def safe_path(root, name):
    if not isinstance(name, str) or "\\" in name or ":" in name:
        raise ValueError("invalid archive path")
    parts = name.split("/")
    if any(p in ("", ".", "..") or p.lower() == ".git" for p in parts):
        raise ValueError("invalid archive path")
    if PurePosixPath(name).is_absolute():
        raise ValueError("absolute archive path")
    target = root
    for part in parts:
        target = target / part
        if target.is_symlink():
            raise ValueError("symlink is not a regular archived file")
    if not target.is_file() or not stat.S_ISREG(target.stat().st_mode):
        raise ValueError("missing or nonregular archived file")
    return target


def fingerprints(path, algorithm=None):
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        blob = hashlib.new(algorithm) if algorithm else None
        if blob:
            blob.update(("blob %d\0" % before.st_size).encode("ascii"))
        size = 0
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            sha.update(block)
            if blob:
                blob.update(block)
            size += len(block)
        after = os.fstat(handle.fileno())
    if size != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("file changed during verification")
    return size, sha.hexdigest(), blob.hexdigest() if blob else None


def make_manifest(root, *, expected_revision=None):
    root = Path(root).resolve(strict=True)
    actual = Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve()
    if actual != root:
        raise ValueError("source must be repository root")
    revision = git(root, "rev-parse", "HEAD").decode().strip()
    algorithm = git(root, "rev-parse", "--show-object-format").decode().strip()
    if algorithm not in ("sha1", "sha256") or not is_hex(revision, 40 if algorithm == "sha1" else 64):
        raise ValueError("unsupported repository object format")
    if expected_revision is not None and revision != expected_revision:
        raise ValueError("source revision differs from independent record")
    records = []
    raw = git(root, "ls-tree", "-r", "-z", "--full-tree", revision)
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        info, name = entry.split(b"\t", 1)
        mode, kind, object_id = info.decode("ascii").split(" ")
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError("unsupported tracked entry")
        name = name.decode("utf-8", errors="strict")
        size, digest, blob = fingerprints(safe_path(root, name), algorithm)
        if blob != object_id:
            raise ValueError("working tree bytes differ from pinned revision")
        records.append({"path": name, "bytes": size, "sha256": digest, "mode": mode})
    if git(root, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("source revision changed during inventory")
    return {"version": VERSION, "revision": revision, "object_format": algorithm,
            "files": records, "count": len(records),
            "bytes": sum(r["bytes"] for r in records)}


def encode_manifest(manifest):
    return (json.dumps(manifest, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def save_manifest(root, output, *, expected_revision=None):
    root = Path(root).resolve(strict=True)
    output = Path(output).expanduser()
    if output.exists() or output.is_symlink():
        raise ValueError("manifest already exists")
    output = output.resolve()
    if output == root or root in output.parents:
        raise ValueError("private manifest must be outside source repository")
    data = make_manifest(root, expected_revision=expected_revision)
    encoded = encode_manifest(data)
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    return {"revision": data["revision"], "files": data["count"], "bytes": data["bytes"],
            "manifest_sha256": hashlib.sha256(encoded).hexdigest(),
            "scope": "tracked_bytes_only"}


def verify_manifest(source, destination, manifest_path, expected_revision, expected_sha256):
    source = Path(source).resolve(strict=True)
    dest = Path(destination).resolve(strict=True)
    if not dest.is_dir() or dest == source or source in dest.parents or dest in source.parents:
        raise ValueError("destination must be a separate directory")
    return verify_destination(dest, manifest_path, expected_revision, expected_sha256)


def strict_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate manifest key")
        result[key] = value
    return result


def restored_files(root):
    """Inventory an isolated plain-file restoration; do not inspect Git metadata."""
    result = set()
    def onerror(error):
        raise error
    for current, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        for name in dirs + files:
            path = Path(current) / name
            if name.lower() == ".git" or path.is_symlink():
                raise ValueError("unexpected Git metadata or symlink in restoration")
            if not path.resolve().is_relative_to(root):
                raise ValueError("restoration entry escapes root")
            if name in files:
                if not stat.S_ISREG(path.stat().st_mode):
                    raise ValueError("nonregular restoration file")
                result.add(path.relative_to(root).as_posix())
    return result


def verify_destination(destination, manifest_path, expected_revision, expected_sha256, *, exact=False):
    """Verify a manifest without requiring the original repository to exist."""
    dest = Path(destination).resolve(strict=True)
    if not dest.is_dir():
        raise ValueError("restoration must be a directory")
    manifest_path = Path(manifest_path)
    if exact and (manifest_path.is_symlink() or manifest_path.resolve().is_relative_to(dest)):
        raise ValueError("manifest must be separate from restoration")
    if not is_hex(expected_sha256, 64):
        raise ValueError("expected manifest SHA-256 required")
    raw = Path(manifest_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("manifest checksum differs from independent record")
    data = json.loads(raw, object_pairs_hook=strict_json)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data.get("version") != VERSION or data.get("revision") != expected_revision:
        raise ValueError("unexpected manifest version or revision")
    algorithm = data.get("object_format")
    if algorithm not in ("sha1", "sha256") or not is_hex(expected_revision, 40 if algorithm == "sha1" else 64):
        raise ValueError("invalid revision")
    records = data.get("files")
    if (not isinstance(records, list) or type(data.get("count")) is not int
            or len(records) != data.get("count") or (exact and not records)):
        raise ValueError("invalid file count")
    observed = restored_files(dest) if exact else None
    seen = set()
    total = 0
    verified = failed = 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("invalid manifest entry")
        name = record.get("path")
        size = record.get("bytes")
        digest = record.get("sha256")
        if (not isinstance(name, str) or name in seen or type(size) is not int or size < 0
                or not is_hex(digest, 64) or record.get("mode") not in ("100644", "100755")):
            raise ValueError("invalid manifest entry")
        seen.add(name)
        total += size
        try:
            target = safe_path(dest, name)
            n, actual_digest, _ = fingerprints(target)
            if n != size or actual_digest != digest:
                failed += 1
            else:
                verified += 1
        except (OSError, ValueError):
            failed += 1
    if type(data.get("bytes")) is not int or total != data.get("bytes"):
        raise ValueError("invalid byte total")
    result = {"revision": expected_revision, "files": len(records), "verified": verified,
              "failed": failed, "bytes": total, "manifest_sha256": expected_sha256,
              "scope": "tracked_bytes_only", "valid": failed == 0}
    if exact:
        if restored_files(dest) != observed:
            raise ValueError("restoration tree changed during verification")
        extra, missing = len(observed - seen), len(seen - observed)
        result.update({"scope": "all_tracked_file_bytes_exact_plain_tree",
                       "extra_files": extra, "missing_paths": missing,
                       "exact_file_set": extra == 0 and missing == 0,
                       "source_repository_required": False,
                       "git_history_verified": False, "independent_custody_verified": False,
                       "deployment_authorized": False,
                       "valid": failed == 0 and extra == 0 and missing == 0})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--source", required=True)
    create.add_argument("--manifest", required=True)
    create.add_argument("--expected-revision", help="Require the complete recorded source revision")
    check = sub.add_parser("verify")
    check.add_argument("--source", required=True)
    check.add_argument("--destination", required=True)
    check.add_argument("--manifest", required=True)
    check.add_argument("--revision", required=True)
    check.add_argument("--sha256", required=True)
    offline = sub.add_parser("verify-standalone", help="Verify an exact restored plain-file tree without the source")
    offline.add_argument("--destination", required=True)
    offline.add_argument("--manifest", required=True)
    offline.add_argument("--revision", required=True)
    offline.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "create":
            result = save_manifest(args.source, args.manifest, expected_revision=args.expected_revision)
        elif args.command == "verify-standalone":
            result = verify_destination(args.destination, args.manifest, args.revision, args.sha256, exact=True)
        else:
            result = verify_manifest(args.source, args.destination, args.manifest,
                                     args.revision, args.sha256)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("valid", True) else 1
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        # Do not print paths, file contents, or command stderr in public logs.
        print(json.dumps({"valid": False, "error": "archive_verification_failed"}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
