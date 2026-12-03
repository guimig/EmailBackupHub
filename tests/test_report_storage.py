import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from report_storage import store_report_html


class ReportStorageTests(unittest.TestCase):
    def test_create_noop_and_one_cent_change(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "report.html"
            self.assertEqual(store_report_html(path, "<td>1,00</td>"), "created")
            mtime = path.stat().st_mtime_ns
            self.assertEqual(store_report_html(path, "<td>1,00</td>"), "identical")
            self.assertEqual(path.stat().st_mtime_ns, mtime)
            self.assertEqual(store_report_html(path, "<td>1,01</td>"), "replaced_same_filename")
            self.assertEqual(path.read_bytes(), b"<td>1,01</td>")
            self.assertEqual(list(Path(root).iterdir()), [path])

    def test_replace_failure_preserves_existing_bytes_and_cleans_temporary(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "report.html"
            path.write_bytes(b"previous")
            with patch("report_storage.os.replace", side_effect=OSError("failure")):
                with self.assertRaises(OSError):
                    store_report_html(path, "new")
            self.assertEqual(path.read_bytes(), b"previous")
            self.assertEqual(list(Path(root).iterdir()), [path])

    def test_sync_failure_does_not_create_partial_report(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "report.html"
            with patch("report_storage.os.fsync", side_effect=OSError("failure")):
                with self.assertRaises(OSError):
                    store_report_html(path, "new")
            self.assertFalse(path.exists())
            self.assertEqual(list(Path(root).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
