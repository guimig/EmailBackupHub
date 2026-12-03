import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from catalog_observation import capture_catalog, observe_catalog_change, emit_catalog_change


def catalog(*slugs):
    return {"reports": [{"slug": slug} for slug in slugs]}


class CatalogObservationTests(unittest.TestCase):
    def test_capture_distinguishes_missing_invalid_and_valid(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "index.json"
            self.assertEqual(capture_catalog(path), ("missing", None))
            for invalid in ("null", "{bad json", '{"reports": [{"slug": "x"}, {"slug": "x"}]}'):
                path.write_text(invalid, encoding="utf-8")
                self.assertEqual(capture_catalog(path), ("invalid", None))
            path.write_text(json.dumps(catalog("x")), encoding="utf-8")
            self.assertEqual(capture_catalog(path), ("valid", catalog("x")))

    def test_disappearance_is_visible_and_unknown_slug_is_not_printed(self):
        before = ("valid", catalog("known", "unknown-private"))
        after = ("valid", catalog("new"))
        result = observe_catalog_change(before, after, {"known": {}})
        self.assertEqual(result["baseline"]["disappeared_known"], ["known"])
        self.assertEqual(result["baseline"]["disappeared_unregistered_count"], 1)
        self.assertTrue(result["has_warnings"])
        self.assertEqual(result["status"], "observed")
        self.assertNotIn("unknown-private", json.dumps(result))

    def test_missing_and_invalid_baselines_do_not_claim_a_comparison(self):
        for state in ("missing", "invalid"):
            result = observe_catalog_change((state, None), ("valid", catalog("known")), {"known": {}})
            self.assertEqual(result["baseline_status"], state)
            self.assertIsNone(result["baseline"])
            self.assertFalse(result["has_warnings"])

    def test_invalid_current_is_not_claimed_as_observed(self):
        result = observe_catalog_change(("valid", catalog("known")), ("invalid", None), {"known": {}})
        self.assertEqual(result["status"], "not_verified")
        self.assertNotIn("baseline", result)

    def test_emit_only_json_and_no_financial_rows(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "index.json"
            path.write_text(json.dumps({"reports":[{"slug":"private-unknown","rows":["do-not-output"]}]}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                result = emit_catalog_change(("missing", None), path)
            self.assertEqual(json.loads(out.getvalue()), result)
            self.assertNotIn("private-unknown", out.getvalue())
            self.assertNotIn("do-not-output", out.getvalue())


if __name__ == "__main__":
    unittest.main()
