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


def make_manifest(root):
    root = Path(root).resolve(strict=True)
    actual = Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve()
    if actual != root:
        raise ValueError("source must be repository root")
    revision = git(root, "rev-parse", "HEAD").decode().strip()
    algorithm = git(root, "rev-parse", "--show-object-format").decode().strip()
    if algorithm not in ("sha1", "sha256") or not is_hex(revision, 40 if algorithm == "sha1" else 64):
        raise ValueError("unsupported repository object format")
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


def save_manifest(root, output):
    root = Path(root).resolve(strict=True)
    output = Path(output).expanduser()
    if output.exists() or output.is_symlink():
        raise ValueError("manifest already exists")
    output = output.resolve()
    if output == root or root in output.parents:
        raise ValueError("private manifest must be outside source repository")
    data = make_manifest(root)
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
    if not is_hex(expected_sha256, 64):
        raise ValueError("expected manifest SHA-256 required")
    raw = Path(manifest_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("manifest checksum differs from independent record")
    data = json.loads(raw)
    if data.get("version") != VERSION or data.get("revision") != expected_revision:
        raise ValueError("unexpected manifest version or revision")
    algorithm = data.get("object_format")
    if algorithm not in ("sha1", "sha256") or not is_hex(expected_revision, 40 if algorithm == "sha1" else 64):
        raise ValueError("invalid revision")
    records = data.get("files")
    if not isinstance(records, list) or len(records) != data.get("count"):
        raise ValueError("invalid file count")
    seen = set()
    total = 0
    verified = failed = 0
    for record in records:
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
    if total != data.get("bytes"):
        raise ValueError("invalid byte total")
    return {"revision": expected_revision, "files": len(records), "verified": verified,
            "failed": failed, "bytes": total, "manifest_sha256": expected_sha256,
            "scope": "tracked_bytes_only", "valid": failed == 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--source", required=True)
    create.add_argument("--manifest", required=True)
    check = sub.add_parser("verify")
    check.add_argument("--source", required=True)
    check.add_argument("--destination", required=True)
    check.add_argument("--manifest", required=True)
    check.add_argument("--revision", required=True)
    check.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "create":
            result = save_manifest(args.source, args.manifest)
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
