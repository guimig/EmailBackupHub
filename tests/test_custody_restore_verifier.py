"""No real financial data, network, or external destination: synthetic Git fixture."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from custody_restore_verifier import (
    CustodyError, build_manifest, manifest_bytes, outside_path,
    verify_restoration, write_private_manifest,
)


class CustodyRestoreTests(unittest.TestCase):
    def fixture(self, scratch):
        source, restored = scratch/"source", scratch/"restored"
        source.mkdir()
        def git(*args):
            return subprocess.check_output(["git", "-C", str(source), *args],
                                           stderr=subprocess.DEVNULL).decode().strip()
        git("init", "-q")
        git("config", "user.name", "Synthetic Test")
        git("config", "user.email", "fixture@example.invalid")
        data = {
            "emails/test/test_01-12-2026.html": b"<p>synthetic source</p>\n",
            "data/snapshots/test/synthetic.json": b'{"fixture":1}\n',
            "data/index.json": b'{"fixture":2}\n',
            "data/retention-plan.json": b'{"fixture":3}\n',
            "test.html": b"<p>synthetic root</p>\n",
            "code.py": b"pass\n",
        }
        for relative, payload in data.items():
            path = source/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        git("add", ".")
        git("commit", "-qm", "synthetic fixture")
        revision = git("rev-parse", "HEAD")
        shutil.copytree(source, restored, ignore=shutil.ignore_patterns(".git"))
        return source, restored, revision

    def test_manifest_matches_exact_restoration_not_custody_authority(self):
        with tempfile.TemporaryDirectory() as temp:
            source, restored, revision = self.fixture(Path(temp))
            manifest = build_manifest(source, revision)
            self.assertEqual(len(manifest["entries"]), 5)
            self.assertNotIn("code.py", {e["path"] for e in manifest["entries"]})
            payload = manifest_bytes(manifest)
            digest = hashlib.sha256(payload).hexdigest()
            result = verify_restoration(restored, payload, digest, revision)
            self.assertEqual(result["verified_files"], 5)
            self.assertTrue(result["restored_bytes_match_manifest"])
            self.assertFalse(result["independent_custody_verified"])
            self.assertFalse(result["deployment_authorized"])

    def test_manifest_requires_immutable_git_bytes_and_exact_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            source, restored, revision = self.fixture(Path(temp))
            with self.assertRaisesRegex(CustodyError, "checkout_revision_mismatch"):
                build_manifest(source, "0"*len(revision))
            path = source/"data/index.json"
            prior = path.read_bytes()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(CustodyError, "checkout_bytes_differ_from_git_blob"):
                build_manifest(source, revision)
            path.write_bytes(prior)
            (source/"data/extra.json").write_bytes(b"extra")
            with self.assertRaisesRegex(CustodyError, "checkout_scope_not_exact"):
                build_manifest(source, revision)

    def test_missing_extra_or_corrupted_restore_and_untrusted_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source, restored, revision = self.fixture(Path(temp))
            payload = manifest_bytes(build_manifest(source, revision))
            digest = hashlib.sha256(payload).hexdigest()
            with self.assertRaisesRegex(CustodyError, "manifest_digest_mismatch"):
                verify_restoration(restored, payload, "0"*64, revision)
            with self.assertRaisesRegex(CustodyError, "manifest_revision_mismatch"):
                verify_restoration(restored, payload, digest, "0"*len(revision))
            path = restored/"data/index.json"
            original = path.read_bytes()
            path.unlink()
            with self.assertRaisesRegex(CustodyError, "restored_scope_not_exact"):
                verify_restoration(restored, payload, digest, revision)
            path.write_bytes(b"altered")
            with self.assertRaisesRegex(CustodyError, "restored_file_identity_mismatch"):
                verify_restoration(restored, payload, digest, revision)
            path.write_bytes(original)
            (restored/"data/extra.json").write_bytes(b"extra")
            with self.assertRaisesRegex(CustodyError, "restored_scope_not_exact"):
                verify_restoration(restored, payload, digest, revision)

    def test_unsafe_manifest_paths_symlinks_and_overwrite_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            source, restored, revision = self.fixture(scratch)
            manifest = build_manifest(source, revision)
            manifest["entries"][0]["path"] = "data/../escape.json"
            payload = manifest_bytes(manifest)
            with self.assertRaisesRegex(CustodyError, "invalid_manifest_entry"):
                verify_restoration(restored, payload, hashlib.sha256(payload).hexdigest(), revision)
            with self.assertRaisesRegex(CustodyError, "manifest_must_be_outside_data_tree"):
                outside_path(source, source/"manifest.json")
            output = outside_path(source, scratch/"manifest.json")
            write_private_manifest(output, b"test")
            with self.assertRaises(FileExistsError):
                write_private_manifest(output, b"overwrite")
            self.assertEqual(output.read_bytes(), b"test")
            path = restored/"data/index.json"
            path.unlink()
            path.symlink_to(source/"data/index.json")
            payload = manifest_bytes(build_manifest(source, revision))
            with self.assertRaisesRegex(CustodyError, "symlink_in_custody_scope"):
                verify_restoration(restored, payload, hashlib.sha256(payload).hexdigest(), revision)


if __name__ == "__main__":
    unittest.main()
