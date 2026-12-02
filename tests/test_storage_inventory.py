import tempfile
import unittest
from pathlib import Path

from storage_inventory import category, inventory_paths


class StorageInventoryTests(unittest.TestCase):
    def test_classification_and_bytes_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {"emails/a/a.html": b"abcd", "data/snapshots/a/x.json": b"12345",
                     "data/reports/a.json": b"{}","data/series/a.json": b"[]",
                     "data/index.json": b"abc", "dashboard.html": b"abcde",
                     "assets/js/a.js": b"a", "experimentos/a.json": b"x", "main.py": b"x"}
            for name, payload in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
            (root / "untracked.txt").write_bytes(b"ignored")
            result = inventory_paths(root, [*files, "main.py"])
            self.assertEqual(result["files"], len(files))
            self.assertEqual(result["bytes"], sum(len(v) for v in files.values()))
            self.assertEqual(result["groups"]["source_html"], {"files": 1, "bytes": 4})
            self.assertEqual(result["groups"]["snapshots"]["bytes"], 5)
            self.assertEqual(result["missing_files"], 0)
            self.assertEqual(len(result["largest"]), len(files))
            self.assertEqual(category("data/cache-index.json"), "other_generated_data")

    def test_missing_and_outside_paths_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = inventory_paths(root, ["missing.json", "../outside.json"])
            self.assertEqual(result["missing_files"], 1)
            self.assertEqual(result["unsafe_paths"], 1)
            self.assertEqual(result["files"], 0)


if __name__ == "__main__":
    unittest.main()
