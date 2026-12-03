import copy
import json
import unittest

from audit_search_partition import project


def fixture(version=None):
    reports, docs = [], []
    for i, period in enumerate(("diaria", "mensal", "historico")):
        slug = f"report-{i}"
        identity = {"slug": slug, "date_iso": "2026-12-02",
                    "json_path": f"data/reports/{slug}.json", "html_path": f"{slug}.html"}
        metadata = {"hash_conteudo": "a" * 64, "periodicidade": period,
                    "exercise_reference": {"status": "indicated" if i == 0 else "unconfirmed"}}
        reports.append({**identity, "metadata": metadata})
        docs.append({**identity, "text": "private-fixture" + (" posição" * (i + 1) * 20)})
        if version:
            docs[-1]["hash_conteudo"] = metadata["hash_conteudo"]
    index = {"schema_version": "1.6", "reports": reports}
    search = {"schema_version": "1.6", "generated_at": "v", "documents": docs}
    if version:
        index["search_version"] = search["search_version"] = version
    return index, search


class PartitionTests(unittest.TestCase):
    def test_projection_is_exact_read_only_and_contains_no_text(self):
        index, search = fixture("1")
        before = copy.deepcopy((index, search))
        result = project(index, search, 3000)
        self.assertTrue(result["ok"])
        self.assertTrue(result["exact_roundtrip"])
        self.assertTrue(result["source_revision_bound"])
        self.assertEqual(result["scenarios"]["all"]["requests"], 4)
        self.assertEqual(result["scenarios"]["monthly"]["reports"], 1)
        self.assertEqual(result["scenarios"]["exercise_not_indicated"]["reports"], 2)
        self.assertEqual(result["scenarios"]["one_largest"]["reports"], 1)
        self.assertEqual(result["extra_storage_if_both_kept_bytes"], result["scenarios"]["all"]["bytes"])
        self.assertNotIn("private-fixture", json.dumps(result))
        self.assertNotIn("report-0", json.dumps(result))
        self.assertEqual((index, search), before)

    def test_legacy_and_empty_filter(self):
        index, search = fixture()
        index["reports"][1]["metadata"]["periodicidade"] = "diaria"
        result = project(index, search, 1000)
        self.assertFalse(result["source_revision_bound"])
        self.assertEqual(result["scenarios"]["monthly"]["reports"], 0)
        self.assertEqual(result["scenarios"]["monthly"]["bytes"], result["manifest"]["bytes"])

    def test_incompatible_inputs_rejected(self):
        for change in ("missing", "duplicate", "hash", "date", "path", "schema", "version", "text"):
            index, search = fixture("1")
            docs = search["documents"]
            if change == "missing":
                docs.pop()
            elif change == "duplicate":
                docs.append(docs[0])
            elif change == "hash":
                docs[0]["hash_conteudo"] = "b" * 64
            elif change == "date":
                docs[0]["date_iso"] = "2026-12-01"
            elif change == "path":
                docs[0]["json_path"] = "other"
            elif change == "schema":
                search["schema_version"] = "2"
            elif change == "version":
                del search["search_version"]
            else:
                docs[0]["text"] = None
            with self.subTest(change=change), self.assertRaises(ValueError):
                project(index, search, 1000)


if __name__ == "__main__":
    unittest.main()
