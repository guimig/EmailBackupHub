"""Synthetic history and private temporary bundle only; no project data."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from archive_manifest import save_manifest
from archive_restore_check import record_refs, verify_restoration, local_git


class IndependentRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root/"source"
        self.source.mkdir()
        self.dest = self.root/"restored"
        self.dest.mkdir()
        self.scratch = self.root/"scratch"
        self.scratch.mkdir(mode=0o700)
        self.bundle = self.root/"archive.bundle"
        self.manifest = self.root/"manifest.json"
        self.git(self.source, "init", "-q", "-b", "main")
        self.git(self.source, "config", "user.name", "Synthetic")
        self.git(self.source, "config", "user.email", "synthetic@example.invalid")
        self.git(self.source, "config", "core.autocrlf", "false")
        (self.source/"report.html").write_bytes(b"<p>First synthetic version</p>\n")
        self.git(self.source, "add", ".")
        self.git(self.source, "commit", "-qm", "first")
        self.first = self.git(self.source, "rev-parse", "HEAD").decode().strip()
        self.git(self.source, "branch", "archive-first")
        self.git(self.source, "tag", "-a", "first-version", "-m", "synthetic tag")
        (self.source/"report.html").write_bytes(b"<p>Second synthetic version</p>\n")
        (self.source/"empty.json").write_bytes(b"")
        self.git(self.source, "add", ".")
        self.git(self.source, "commit", "-qm", "second")
        info = save_manifest(self.source, self.manifest)
        refs = record_refs(self.source)
        self.git(self.source, "bundle", "create", str(self.bundle), "--all", "HEAD")
        self.kwargs = {"revision": info["revision"], "manifest_sha256": info["manifest_sha256"],
                       "bundle_sha256": hashlib.sha256(self.bundle.read_bytes()).hexdigest(),
                       "refs_sha256": refs["refs_sha256"], "private_scratch": self.scratch}
        self.git(self.dest, "init", "-q", "-b", "restore")
        self.git(self.dest, "config", "core.autocrlf", "false")
        self.git(self.dest, "fetch", "-q", "--no-tags", str(self.bundle), "refs/*:refs/*", "HEAD")
        self.git(self.dest, "checkout", "-q", "--detach", info["revision"])

    def git(self, root, *args):
        return local_git(root, *args)

    def verify(self, **changes):
        args = {**self.kwargs, **changes}
        # CI may set benign GIT_* variables. The local checker requires a
        # clean caller environment for the existing manifest generator.
        with patch.dict(os.environ, {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}, clear=True):
            return verify_restoration(self.dest, self.manifest, self.bundle, **args)

    def test_independent_restore_after_original_unavailable(self):
        shutil.rmtree(self.source)
        result = self.verify()
        self.assertTrue(result["valid"])
        self.assertEqual(result["files"], 2)
        self.assertEqual(result["refs"], 3)
        self.assertTrue(result["git_fsck_passed"])
        self.assertTrue(result["bundle_payload_unpacked_and_fsck_passed"])
        self.assertEqual(list(self.scratch.iterdir()), [])
        self.assertFalse(result["original_checkout_required"])
        self.assertFalse(result["deployment_authorized"])
        self.assertEqual(self.git(self.dest, "show", self.first+":report.html"),
                         b"<p>First synthetic version</p>\n")
        self.assertEqual(self.git(self.dest, "rev-list", "--count", "HEAD").strip(), b"2")

    def test_missing_ref_and_wrong_revision_rejected(self):
        self.git(self.dest, "update-ref", "-d", "refs/heads/archive-first")
        with self.assertRaisesRegex(ValueError, "references mismatch"):
            self.verify()
        self.git(self.dest, "update-ref", "refs/heads/archive-first", self.first)
        self.git(self.dest, "checkout", "-q", "--detach", self.first)
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            self.verify()

    def test_changed_checkout_and_manifest_rejected(self):
        (self.dest/"report.html").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.verify()
        self.manifest.write_bytes(self.manifest.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError, "manifest checksum mismatch"):
            self.verify()

    def test_tampered_bundle_and_untrusted_ref_digest_rejected(self):
        with self.assertRaisesRegex(ValueError, "references mismatch"):
            self.verify(refs_sha256="0"*64)
        self.bundle.write_bytes(self.bundle.read_bytes()+b"changed")
        with self.assertRaisesRegex(ValueError, "bundle checksum mismatch"):
            self.verify()

    def test_truncated_pack_with_matching_recorded_digest_rejected(self):
        # Git verifies the header even when the payload was lost before the
        # checksum was independently recorded. A healthy checkout is not
        # sufficient evidence that this particular bundle can be restored.
        raw = self.bundle.read_bytes()
        boundary = raw.index(b"\n\nPACK") + 2
        self.bundle.write_bytes(raw[:boundary] + b"PACK")
        self.git(self.dest, "bundle", "verify", str(self.bundle))
        self.git(self.dest, "bundle", "list-heads", str(self.bundle))
        with self.assertRaises(subprocess.CalledProcessError):
            self.verify(bundle_sha256=hashlib.sha256(self.bundle.read_bytes()).hexdigest())
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_scratch_isolation_and_permissions(self):
        with self.assertRaisesRegex(ValueError, "scratch must be separate"):
            self.verify(private_scratch=self.dest)
        if os.name == "posix":
            self.scratch.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "private scratch must be owned"):
                self.verify()
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_thin_bundle_and_external_object_store_rejected(self):
        thin = self.root/"thin.bundle"
        self.git(self.source, "bundle", "create", str(thin), "HEAD", "^"+self.first)
        with patch.dict(os.environ, {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}, clear=True):
            with self.assertRaises((ValueError, subprocess.SubprocessError)):
                verify_restoration(self.dest, self.manifest, thin,
                    **{**self.kwargs, "bundle_sha256": hashlib.sha256(thin.read_bytes()).hexdigest()})
        alt = self.dest/".git/objects/info/alternates"
        alt.write_text(str(self.source/".git/objects")+"\n")
        with self.assertRaisesRegex(ValueError, "external object store"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
