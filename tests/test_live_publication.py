import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from verify_live_publication import FILES, ProbeError, audit, fetch_public, fingerprint


class LivePublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for path in FILES:
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(("private-fixture " + path).encode())

    def fake_fetch(self, path):
        raw = (self.root / path).read_bytes()
        return hashlib.sha256(raw).digest(), len(raw)

    def test_exact_file_comparison_and_no_content_disclosure(self):
        result = audit(self.root, self.fake_fetch)
        self.assertTrue(result["ok"])
        self.assertEqual(result["matched"], len(FILES))
        self.assertNotIn("private-fixture", json.dumps(result))
        self.assertFalse(result["browser_runtime_verified"])

    def test_same_size_different_content_is_a_failure(self):
        def fetch(path):
            digest, size = self.fake_fetch(path)
            return (b"x" * 32, size) if path.endswith("dashboard-core.json") else (digest, size)
        result = audit(self.root, fetch)
        self.assertFalse(result["ok"])
        self.assertEqual(result["matched"], len(FILES) - 1)
        self.assertEqual([v["status"] for v in result["files"] if v["endpoint"].endswith("dashboard-core.json")],
                         ["content_mismatch"])

    def test_missing_local_and_remote_unavailable_are_distinct(self):
        (self.root / FILES[0]).unlink()
        def fetch(path):
            if path == FILES[1]:
                raise ProbeError("http_404")
            return self.fake_fetch(path)
        result = audit(self.root, fetch)
        self.assertEqual(result["files"][0]["status"], "local_file_missing_or_unsafe")
        self.assertEqual(result["files"][1]["status"], "http_404")
        self.assertFalse(result["ok"])

    def test_limit_and_fixed_endpoint_no_network(self):
        with self.assertRaisesRegex(ProbeError, "body_exceeds_limit"):
            fingerprint(BytesIO(b"abc"), 2)
        self.assertEqual(fingerprint(BytesIO(b"abc"), 3)[1], 3)
        with patch("verify_live_publication.build_opener") as opener:
            with self.assertRaisesRegex(ProbeError, "unexpected_endpoint"):
                fetch_public("https://example.com/")
            opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
