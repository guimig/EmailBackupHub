import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from audit_catalog_coverage import audit_catalog, main


def catalog(*slugs):
    return {"reports": [{"slug": s} for s in slugs]}


class CatalogCoverageTests(unittest.TestCase):
    def test_expected_absence_is_warning_not_financial_zero(self):
        result = audit_catalog(catalog("present", "new-report"), {
            "present": {}, "monthly": {"periodicidade": "mensal"},
            "historical": {"periodicidade": "historico"}, "other": {},
        })
        self.assertEqual(result["defined_present"], 1)
        self.assertEqual(result["missing_defined_count"], 3)
        self.assertEqual(result["missing_defined"], {
            "historical": ["historical"], "recurring": ["monthly"], "unspecified": ["other"],
        })
        self.assertEqual(result["unregistered_present_count"], 1)
        self.assertTrue(result["has_warnings"])
        self.assertIsNone(result["baseline"])

    def test_disappearance_relative_to_baseline_and_unknown_minimization(self):
        result = audit_catalog(catalog("present", "new-report"), {"present": {}, "old": {}},
                               catalog("present", "old", "private-unknown"))
        self.assertEqual(result["baseline"]["disappeared_known"], ["old"])
        self.assertEqual(result["baseline"]["disappeared_unregistered_count"], 1)
        self.assertEqual(result["baseline"]["new_count"], 1)
        self.assertNotIn("private-unknown", json.dumps(result))

    def test_complete_catalog_without_baseline(self):
        result = audit_catalog(catalog("report"), {"report": {}})
        self.assertFalse(result["has_warnings"])
        self.assertEqual(result["missing_defined_count"], 0)

    def test_invalid_or_duplicate_catalog_fails(self):
        for bad in (None, {}, catalog("report", "report"), catalog("../report")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit_catalog(bad, {})
        with self.assertRaises(ValueError):
            audit_catalog(catalog("report"), {}, {})

    def test_cli_invalid_baseline_is_not_silent_success(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "data"
            data.mkdir()
            (data / "index.json").write_text(json.dumps(catalog("report")), encoding="utf-8")
            baseline = Path(root) / "baseline.json"
            baseline.write_text("null", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(["--root", root, "--previous-index", str(baseline)])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(out.getvalue())["error"], "invalid_input")


if __name__ == "__main__":
    unittest.main()
