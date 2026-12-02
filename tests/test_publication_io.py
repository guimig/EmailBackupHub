import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import data_generator
import publication_io as io


class PublicationIOTests(unittest.TestCase):
    def setUp(self):
        self.old_index = {"generated_at": "old", "reports": [{"saldo": "1,00"}]}
        self.old_summary = {"generated_at": "old", "reports": {"a": {"saldo": "1,00"}}}
        self.index = {**self.old_index, "generated_at": "new"}
        self.summary = {**self.old_summary, "generated_at": "new"}

    def version(self, old_index=None, old_summary=None, index=None, summary=None):
        return io.paired_publication_timestamp(
            self.old_index if old_index is None else old_index,
            self.old_summary if old_summary is None else old_summary,
            self.index if index is None else index,
            self.summary if summary is None else summary, "new")

    def test_both_unchanged_keep_shared_version(self):
        self.assertEqual(self.version(), "old")

    def test_one_cent_or_changed_summary_advances_both(self):
        self.assertEqual(self.version(index={**self.index, "reports": [{"saldo": "1,01"}]}), "new")
        self.assertEqual(self.version(summary={**self.summary, "reports": {}}), "new")

    def test_missing_invalid_or_mismatched_previous_companion(self):
        self.assertEqual(self.version(old_index={}), "new")
        self.assertEqual(self.version(old_summary=[]), "new")
        self.assertEqual(self.version(old_summary={**self.old_summary, "generated_at": "different"}), "new")

    def test_public_helpers_remain_available_to_existing_consumers(self):
        self.assertIs(data_generator.read_json, io.read_json)
        self.assertIs(data_generator.write_json, io.write_json)
        self.assertIs(data_generator.preserve_generated_at_if_unchanged, io.preserve_generated_at_if_unchanged)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "sample.json"
            self.assertEqual(io.read_json(path, {}), {})
            self.assertTrue(io.write_json(path, self.old_index))
            self.assertFalse(io.write_json(path, self.old_index))
            self.assertEqual(io.preserve_generated_at_if_unchanged(path, self.index), self.old_index)
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(io.read_json(path, {}), {})


if __name__ == "__main__":
    unittest.main()
