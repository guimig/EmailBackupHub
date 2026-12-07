"""Only synthetic Git trees and fixture bytes are used."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from archive_manifest import make_manifest, save_manifest, verify_destination, verify_manifest


class ArchiveManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "src"
        self.source.mkdir()
        self.dest = self.root / "backup"
        self.dest.mkdir()
        self.manifest = self.root / "private.json"
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "core.autocrlf", "false")
        (self.source / "nested").mkdir()
        (self.source / "nested" / "report.html").write_bytes(b"<p>synthetic</p>\n")
        (self.source / "empty.json").write_bytes(b"")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        shutil.copytree(self.source / "nested", self.dest / "nested")
        shutil.copy2(self.source / "empty.json", self.dest / "empty.json")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.source), *args],
                                       stderr=subprocess.DEVNULL)

    def verify(self, record):
        return verify_manifest(self.source, self.dest, self.manifest,
                               record["revision"], record["manifest_sha256"])

    def test_exact_archive(self):
        record = save_manifest(self.source, self.manifest)
        self.assertEqual(record["files"], 2)
        self.assertTrue(self.verify(record)["valid"])
        self.assertEqual(self.verify(record)["verified"], 2)

    def offline(self, record):
        return verify_destination(self.dest, self.manifest, record["revision"],
                                  record["manifest_sha256"], exact=True)

    def test_standalone_after_source_unavailable(self):
        revision = self.git("rev-parse", "HEAD").decode().strip()
        record = save_manifest(self.source, self.manifest, expected_revision=revision)
        shutil.rmtree(self.source)
        result = self.offline(record)
        self.assertTrue(result["valid"])
        self.assertTrue(result["exact_file_set"])
        self.assertEqual(result["verified"], 2)
        self.assertFalse(result["source_repository_required"])
        self.assertFalse(result["git_history_verified"])
        self.assertFalse(result["independent_custody_verified"])
        self.assertFalse(result["deployment_authorized"])

    def test_standalone_rejects_extra_missing_and_changed_files(self):
        record = save_manifest(self.source, self.manifest)
        extra = self.dest / "extra.json"
        extra.write_bytes(b"extra")
        result = self.offline(record)
        self.assertFalse(result["valid"])
        self.assertEqual(result["extra_files"], 1)
        self.assertTrue(self.verify(record)["valid"])  # Preserve old interface semantics.
        extra.unlink()
        (self.dest / "empty.json").unlink()
        (self.dest / "nested" / "report.html").write_bytes(b"changed")
        result = self.offline(record)
        self.assertFalse(result["valid"])
        self.assertEqual(result["missing_paths"], 1)
        self.assertEqual(result["failed"], 2)

    def test_standalone_requires_separate_manifest_and_plain_tree(self):
        record = save_manifest(self.source, self.manifest)
        inside = self.dest / "manifest.json"
        inside.write_bytes(self.manifest.read_bytes())
        with self.assertRaises(ValueError):
            verify_destination(self.dest, inside, record["revision"], record["manifest_sha256"], exact=True)
        inside.unlink()
        (self.dest / ".git").mkdir()
        with self.assertRaises(ValueError):
            self.offline(record)
        (self.dest / ".git").rmdir()
        try:
            (self.dest / "alias").symlink_to(self.source / "nested", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink not available")
        with self.assertRaises(ValueError):
            self.offline(record)

    def test_revision_pin_and_duplicate_manifest_key(self):
        revision = self.git("rev-parse", "HEAD").decode().strip()
        with self.assertRaises(ValueError):
            save_manifest(self.source, self.manifest, expected_revision="0" * len(revision))
        self.assertFalse(self.manifest.exists())
        record = save_manifest(self.source, self.manifest, expected_revision=revision)
        raw = self.manifest.read_bytes().replace(b'"version":1', b'"version":1,"version":1')
        self.manifest.write_bytes(raw)
        with self.assertRaises(ValueError):
            verify_destination(self.dest, self.manifest, revision, hashlib.sha256(raw).hexdigest(), exact=True)

    def test_missing_and_changed_files(self):
        record = save_manifest(self.source, self.manifest)
        (self.dest / "empty.json").unlink()
        (self.dest / "nested" / "report.html").write_bytes(b"changed")
        self.assertEqual(self.verify(record)["failed"], 2)
        self.assertFalse(self.verify(record)["valid"])

    def test_dirty_source_refused(self):
        (self.source / "empty.json").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            make_manifest(self.source)

    def test_manifest_tamper_refused(self):
        record = save_manifest(self.source, self.manifest)
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.verify(record)

    def test_manifest_path_and_overwrite_refused(self):
        with self.assertRaises(ValueError):
            save_manifest(self.source, self.source / "manifest.json")
        save_manifest(self.source, self.manifest)
        with self.assertRaises(ValueError):
            save_manifest(self.source, self.manifest)

    def test_source_as_destination_refused(self):
        record = save_manifest(self.source, self.manifest)
        with self.assertRaises(ValueError):
            verify_manifest(self.source, self.source, self.manifest,
                            record["revision"], record["manifest_sha256"])

    def test_symlink_destination_refused(self):
        record = save_manifest(self.source, self.manifest)
        target = self.dest / "empty.json"
        target.unlink()
        try:
            target.symlink_to(self.source / "empty.json")
        except (OSError, NotImplementedError):
            self.skipTest("symlink not available")
        self.assertEqual(self.verify(record)["failed"], 1)

    def test_path_traversal_refused(self):
        record = save_manifest(self.source, self.manifest)
        data = json.loads(self.manifest.read_text())
        data["files"][0]["path"] = "../empty.json"
        raw = json.dumps(data).encode()
        self.manifest.write_bytes(raw)
        result = verify_manifest(self.source, self.dest, self.manifest,
                                 record["revision"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(result["valid"])


if __name__ == "__main__":
    unittest.main()
