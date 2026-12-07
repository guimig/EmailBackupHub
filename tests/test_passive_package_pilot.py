"""Synthetic source/derived representations and financial identity."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from historical_catalog_pilot import historical_catalog_html
from historical_publication_pilot import FULL_RETENTION_PROFILE, RECENT_PROFILE, WEEKLY_PROFILE, ProjectionError
from passive_package_pilot import (
    MANIFEST, PROFILE, interstitial, transform_site, updated_document, view_path,
)
from publication_candidate import access_page_html, read_json, write_bytes, write_json


class PassivePackageTests(unittest.TestCase):
    def fixture(self, site):
        source = "emails/synthetic/synthetic_05-12-2026.html"
        historic = "emails/synthetic/synthetic_30-11-2026.html"
        snapshot = "data/snapshots/synthetic/2026-11-30-" + "a"*12 + ".json"
        content = b"<html><body><table><tr><td>R$ 1.234,56</td></tr></table></body></html>"
        digest = hashlib.sha256(content).hexdigest()
        marker = {"source_hash_basis": "original_html_before_publication_masking",
                  "original_blob_sha256": digest, "candidate_html_sha256": digest,
                  "masked": False}
        common = {"slug": "synthetic", "title": "Relatorio sintetico",
                  "metadata": {"hash_conteudo": digest, "row_count": 1},
                  "publication_source": marker}
        report = {**common, "date_iso": "2026-12-05", "html_path": source,
                  "json_path": "data/reports/synthetic.json", "series_path": "data/series/synthetic.json"}
        old = {**common, "date_iso": "2026-11-30", "date": "30/11/2026",
               "html_path": historic, "rows": [{"Valor": "1.234,56"}],
               "metrics": {"test": 1234.56}}
        record = {"slug": "synthetic", "date_iso": "2026-11-30", "source": historic,
                  "snapshot": snapshot, "digest": digest, "reasons": {"monthly_close"},
                  "current": False, "exercise": {"status": "unconfirmed"}}
        index = {"generated_at": "2026-12-05T12:00:00-03:00", "reports": [report],
                 "history_count": 1, "archive_history_count": 2, "api": {},
                 "publication": {"profile": "historical_candidate",
                                 "historical_profile": PROFILE, "deployment_authorized": False}}
        write_json(site, "data/index.json", index)
        write_json(site, report["json_path"], {**report, "metrics": {"test": 1234.56}})
        write_json(site, report["series_path"], {"series": []})
        write_json(site, snapshot, old)
        write_bytes(site, source, content)
        write_bytes(site, historic, content)
        write_bytes(site, "synthetic.html", access_page_html(report))
        write_bytes(site, "relatorios.html", historical_catalog_html(index, PROFILE, [record]))
        for name in ("dashboard.html", "index.html", "report-viewer.html"):
            write_bytes(site, name, b"<html></html>")
        return index, record, old

    def test_complete_stage_separates_source_and_view(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            index, record, old = self.fixture(site)
            before = read_json(site, "data/reports/synthetic.json")
            result = transform_site(site, scratch, [record])
            self.assertTrue(result["ok"])
            self.assertEqual(result["source_interstitials"], 2)
            self.assertEqual(result["separate_passive_views"], 2)
            self.assertFalse(result["source_html_available"])
            self.assertFalse(result["deployment_authorized"])
            manifest = read_json(site, MANIFEST)
            self.assertEqual(len(manifest["entries"]), 2)
            for entry in manifest["entries"]:
                source, view = entry["source_path"], entry["view_path"]
                self.assertEqual(view, view_path(source))
                self.assertEqual((site/source).read_bytes(), interstitial(source, view))
                self.assertIn("R$ 1.234,56", (site/view).read_text())
                self.assertNotIn("R$ 1.234,56", (site/source).read_text())
            for path, original in (("data/reports/synthetic.json", before),
                                   (record["snapshot"], old)):
                actual = read_json(site, path)
                marker = actual.pop("publication_source")
                self.assertEqual(actual, {k:v for k,v in original.items() if k != "publication_source"})
                self.assertFalse(marker["source_html_available"])
                self.assertFalse(marker["passive_view_is_original"])
                self.assertNotIn("candidate_html_sha256", marker)
            with self.assertRaises(ProjectionError):
                transform_site(site, scratch, [record])

    def test_monthly_profile_and_unknown_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            index, record, _ = self.fixture(site)
            with self.assertRaisesRegex(ProjectionError, "unknown_historical_profile"):
                transform_site(site, scratch, [record], profile="unknown")
            index["publication"]["historical_profile"] = "monthly"
            write_json(site, "data/index.json", index)
            write_bytes(site, "relatorios.html", historical_catalog_html(index, "monthly", [record]))
            result = transform_site(site, scratch, [record], profile="monthly")
            self.assertTrue(result["ok"])
            self.assertEqual(result["profile"], "monthly")

    def test_weekly_only_pair_and_measured_oversize(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            index, record, old = self.fixture(site)
            record["reasons"] = {"weekly"}
            index["publication"]["historical_profile"] = WEEKLY_PROFILE
            write_json(site, "data/index.json", index)
            write_bytes(site, "relatorios.html", historical_catalog_html(index, WEEKLY_PROFILE, [record]))
            with self.assertRaisesRegex(ProjectionError, "oversize_measurement_not_allowed"):
                transform_site(site, scratch, [record], profile=PROFILE, allow_oversize_measurement=True)
            with patch("passive_package_pilot.BUDGET", 1):
                result = transform_site(site, scratch, [record], profile=WEEKLY_PROFILE,
                                        allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertFalse(result["fits_1gb_planning_budget"])
            self.assertFalse(result["budget_gate_enforced"])
            self.assertFalse(result["deployment_authorized"])
            self.assertEqual(result["historical_snapshots"], 1)
            self.assertEqual(result["source_interstitials"], 2)
            actual = read_json(site, record["snapshot"])
            self.assertEqual(actual["metrics"], old["metrics"])

    def test_full_scope_requires_snapshot_for_current_and_daily_source(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            index, record, old = self.fixture(site)
            index["publication"]["historical_profile"] = FULL_RETENTION_PROFILE
            record["reasons"] = {"recent_daily"}
            write_json(site, "data/index.json", index)
            with self.assertRaisesRegex(ProjectionError, "incomplete_full_retention_profile"):
                transform_site(site, scratch, [record], profile=FULL_RETENTION_PROFILE)
            current = index["reports"][0]
            snapshot = "data/snapshots/synthetic/2026-12-05-" + record["digest"][:12] + ".json"
            current_record = {**record, "source": current["html_path"], "snapshot": snapshot,
                              "date_iso": current["date_iso"], "reasons": {"latest"}, "current": True}
            write_json(site, snapshot, {**old, "html_path": current["html_path"],
                                        "date_iso": current["date_iso"], "date": "05/12/2026"})
            index["history_count"] = 2
            write_json(site, "data/index.json", index)
            rows = [record, current_record]
            write_bytes(site, "relatorios.html", historical_catalog_html(index, FULL_RETENTION_PROFILE, rows))
            result = transform_site(site, scratch, rows, profile=FULL_RETENTION_PROFILE,
                                    allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertEqual(result["historical_snapshots"], 2)
            self.assertEqual(result["source_interstitials"], 2)
            self.assertFalse(result["deployment_authorized"])

    def test_recent_scope_requires_current_snapshot_and_preserves_daily_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            index, record, old = self.fixture(site)
            index["publication"]["historical_profile"] = RECENT_PROFILE
            record["reasons"] = {"recent_daily"}
            write_json(site, "data/index.json", index)
            with self.assertRaisesRegex(ProjectionError, "incomplete_recent_current_selection"):
                transform_site(site, scratch, [record], profile=RECENT_PROFILE)
            current = index["reports"][0]
            snapshot = "data/snapshots/synthetic/2026-12-05-" + record["digest"][:12] + ".json"
            current_record = {**record, "source": current["html_path"], "snapshot": snapshot,
                              "date_iso": current["date_iso"], "reasons": {"latest"}, "current": True}
            write_json(site, snapshot, {**old, "html_path": current["html_path"],
                                        "date_iso": current["date_iso"], "date": "05/12/2026"})
            index["history_count"] = 2
            index["archive_history_count"] = 3
            write_json(site, "data/index.json", index)
            outside = {**record, "source": "emails/synthetic/synthetic_01-11-2026.html",
                       "snapshot": "data/snapshots/synthetic/2026-11-01-" + record["digest"][:12] + ".json",
                       "date_iso": "2026-11-01"}
            rows = [record, current_record]
            write_bytes(site, "relatorios.html", historical_catalog_html(index, RECENT_PROFILE, rows))
            result = transform_site(site, scratch, [*rows, outside], profile=RECENT_PROFILE,
                                    allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertEqual(result["historical_snapshots"], 2)
            self.assertEqual(result["source_interstitials"], 2)
            self.assertEqual(read_json(site, record["snapshot"])["metrics"], old["metrics"])
            self.assertFalse(result["deployment_authorized"])

    def test_refuses_non_disposable_and_missing_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            site = scratch/"stage"
            _, record, old = self.fixture(site)
            with self.assertRaisesRegex(ProjectionError, "site_not_disposable"):
                transform_site(site, site, [record])
            with self.assertRaisesRegex(ProjectionError, "document_projection_identity_mismatch"):
                updated_document(old, {"source_path": old["html_path"],
                                       "source_hash": "0"*64, "masked_source_sha256": "0"*64})

    def test_invalid_view_paths(self):
        for path in ("../emails/x/a.html", "emails/../a.html", "emails/a/b/c.html",
                     "emails/a/b.json", "emails/a/b\\c.html"):
            with self.subTest(path=path), self.assertRaises(ProjectionError):
                view_path(path)


if __name__ == "__main__":
    unittest.main()
