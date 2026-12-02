"""Only synthetic Git trees and fixture bytes are used."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from archive_manifest import make_manifest, save_manifest, verify_manifest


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
