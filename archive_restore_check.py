"""Local, read-only verification of an independently restored Git archive.

The real bundle, manifest and restored checkout must remain private. This
does not create a backup, fetch any remote, modify the restored checkout or
authorize release. A temporary object database is populated only inside an
explicit private scratch directory. Run in a trusted, controlled environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import stat

from archive_manifest import encode_manifest, fingerprints, is_hex, make_manifest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local_git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file",
        "GIT_OPTIONAL_LOCKS": "0",
    })
    return subprocess.check_output(["git", "-C", str(root), *args], env=env,
                                   stderr=subprocess.DEVNULL)


def repository_identity(root):
    root = Path(root).resolve(strict=True)
    git_dir = root / ".git"
    require(git_dir.is_dir() and not git_dir.is_symlink(), "full standalone checkout required")
    actual = Path(os.fsdecode(local_git(root, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve()
    require(actual == root, "repository root required")
    require(local_git(root, "rev-parse", "--is-shallow-repository").strip() == b"false",
            "shallow repository refused")
    for name in ("objects/info/alternates", "objects/info/http-alternates", "info/grafts", "commondir"):
        require(not (git_dir/name).exists() and not (git_dir/name).is_symlink(),
                "external object store or history override refused")
    for name in ("objects", "objects/pack", "objects/info"):
        require(not (git_dir/name).is_symlink(), "symbolic object store refused")
    require(not any((git_dir/"objects"/"pack").glob("*.promisor")), "partial clone refused")
    config = local_git(root, "config", "--local", "--no-includes", "--list").decode("utf-8")
    for line in config.splitlines():
        key = line.partition("=")[0].lower()
        require(key != "extensions.partialclone" and not key.endswith(".promisor")
                and not key.startswith("include.") and not key.startswith("includeif."),
                "partial clone or external configuration refused")
    algorithm = local_git(root, "rev-parse", "--show-object-format").decode().strip()
    require(algorithm in ("sha1", "sha256"), "unsupported object format")
    size = 40 if algorithm == "sha1" else 64
    revision = local_git(root, "rev-parse", "HEAD").decode().strip()
    require(is_hex(revision, size), "invalid revision")
    refs = {}
    for line in local_git(root, "for-each-ref", "--format=%(objectname) %(refname)").decode("utf-8").splitlines():
        digest, name = line.split(" ", 1)
        require(is_hex(digest, size) and name.startswith("refs/")
                and not name.startswith("refs/replace/") and name not in refs, "invalid reference")
        refs[name] = digest
    require(bool(refs), "no references to verify")
    return root, algorithm, revision, refs


def refs_digest(refs):
    encoded = json.dumps(refs, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_refs(source):
    _, algorithm, revision, refs = repository_identity(source)
    return {"scope": "source_ref_object_ids_only", "revision": revision,
            "object_format": algorithm, "refs": len(refs), "refs_sha256": refs_digest(refs)}


def private_scratch_directory(root, scratch):
    scratch = Path(scratch).resolve(strict=True)
    require(scratch.is_dir() and scratch != root
            and not scratch.is_relative_to(root) and not root.is_relative_to(scratch),
            "private scratch must be separate from restored checkout")
    if os.name == "posix":
        info = scratch.stat()
        require(info.st_uid == os.getuid() and not (stat.S_IMODE(info.st_mode) & 0o077),
                "private scratch must be owned by the caller and inaccessible to group/others")
    return scratch


def bundle_identity(bundle, algorithm, scratch, revision, expected_refs):
    """Validate the payload in an empty object store, not just its header."""
    size = 40 if algorithm == "sha1" else 64
    with tempfile.TemporaryDirectory(prefix="ebh-bundle-check-", dir=scratch) as temp:
        local_git(temp, "init", "--bare", "--template=", "--object-format="+algorithm, "--quiet")
        local_git(temp, "bundle", "verify", str(bundle))
        raw = local_git(temp, "bundle", "list-heads", str(bundle)).decode("utf-8")
        refs, head = {}, None
        for line in raw.splitlines():
            digest, name = line.split(" ", 1)
            require(is_hex(digest, size), "invalid bundle object")
            if name == "HEAD":
                require(head is None, "duplicate bundle head")
                head = digest
            else:
                require(name.startswith("refs/") and not name.startswith("refs/replace/")
                        and name not in refs, "invalid bundle reference")
                refs[name] = digest
        require(bool(refs) and head == revision and refs == expected_refs,
                "bundle reference mismatch")
        # verify/list-heads alone can succeed on a truncated pack. Import the
        # actual bundle into this independent empty store and verify all refs.
        unpacked = local_git(temp, "bundle", "unbundle", str(bundle)).decode("utf-8")
        require(sorted(unpacked.splitlines()) == sorted(raw.splitlines()),
                "unpacked bundle references mismatch")
        for name, digest in refs.items():
            local_git(temp, "update-ref", "--no-deref", name, digest)
        local_git(temp, "update-ref", "--no-deref", "HEAD", head)
        local_git(temp, "fsck", "--full", "--strict", "--no-reflogs")
    return head, refs


def verify_restoration(destination, manifest_path, bundle_path, *, revision,
                       manifest_sha256, bundle_sha256, refs_sha256, private_scratch):
    require(all(is_hex(x, 64) for x in (manifest_sha256, bundle_sha256, refs_sha256)),
            "independent checksums required")
    root, algorithm, actual_revision, refs = repository_identity(destination)
    require(actual_revision == revision, "restored revision mismatch")
    require(refs_digest(refs) == refs_sha256, "restored references mismatch")
    manifest = Path(manifest_path).resolve(strict=True)
    bundle = Path(bundle_path).resolve(strict=True)
    require(manifest.is_file() and bundle.is_file() and manifest != bundle
            and not manifest.is_relative_to(root) and not bundle.is_relative_to(root),
            "backup inputs must be outside restored checkout")
    manifest_bytes = manifest.read_bytes()
    require(hashlib.sha256(manifest_bytes).hexdigest() == manifest_sha256, "manifest checksum mismatch")
    bundle_size, digest, _ = fingerprints(bundle)
    require(digest == bundle_sha256, "bundle checksum mismatch")
    scratch = private_scratch_directory(root, private_scratch)
    head, archived_refs = bundle_identity(bundle, algorithm, scratch, revision, refs)
    require(head == revision and archived_refs == refs and refs_digest(archived_refs) == refs_sha256,
            "bundle reference mismatch")
    # fsck also verifies reachable objects, not merely the checked-out files.
    # No lazy fetch, replacements or remote protocols are permitted here.
    local_git(root, "fsck", "--full", "--strict", "--no-reflogs")
    # The existing manifest generator checks actual tracked bytes against the
    # pinned Git objects. An exact manifest digest requires the same full tree.
    # Reject a caller's GIT_* overrides before invoking that existing function.
    require(not any(k.startswith("GIT_") for k in os.environ), "Git environment overrides refused")
    restored = make_manifest(root)
    require(encode_manifest(restored) == manifest_bytes, "restored tracked manifest mismatch")
    require(repository_identity(root)[1:] == (algorithm, revision, refs), "restored refs changed")
    final_size, final_digest, _ = fingerprints(bundle)
    require((final_size, final_digest) == (bundle_size, digest)
            and manifest.read_bytes() == manifest_bytes, "backup input changed")
    return {
        "scope": "restored_tracked_bytes_and_bundle_refs",
        "valid": True, "revision": revision, "object_format": algorithm,
        "files": restored["count"], "bytes": restored["bytes"], "refs": len(refs),
        "bundle_bytes": bundle_size, "bundle_verified_in_empty_repository": True,
        "bundle_payload_unpacked_and_fsck_passed": True,
        "refs_match_independent_digest": True, "git_fsck_passed": True,
        "tracked_manifest_exact": True,
        "original_checkout_required": False, "custody_or_isolation_certified": False,
        "unreachable_objects_or_reflogs_verified": False,
        "filesystem_metadata_or_symbolic_ref_targets_verified": False,
        "deployment_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    source = commands.add_parser("record-refs")
    source.add_argument("--source", type=Path, required=True)
    verify = commands.add_parser("verify-restored")
    for key in ("destination", "manifest", "bundle", "private-scratch"):
        verify.add_argument("--"+key, type=Path, required=True)
    for key in ("revision", "manifest-sha256", "bundle-sha256", "refs-sha256"):
        verify.add_argument("--"+key, required=True)
    args = parser.parse_args()
    try:
        if args.command == "record-refs":
            result = record_refs(args.source)
        else:
            result = verify_restoration(args.destination, args.manifest, args.bundle,
                revision=args.revision, manifest_sha256=args.manifest_sha256,
                bundle_sha256=args.bundle_sha256, refs_sha256=args.refs_sha256,
                private_scratch=args.private_scratch)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"scope": "archive_restore_verification", "valid": False,
                          "error": "restore_verification_failed", "deployment_authorized": False}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
