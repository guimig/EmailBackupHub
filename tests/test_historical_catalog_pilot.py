import json
from pathlib import Path
import tempfile
import unittest

import test_historical_publication_pilot as fixtures
from historical_catalog_pilot import stage_profile, verify_catalog
from historical_publication_pilot import FULL_RETENTION_PROFILE, RECENT_PROFILE, WEEKLY_PROFILE, selected_records, ProjectionError
from publication_candidate import current_catalog, current_catalog_html, stage_file_hashes, write_json, write_bytes


class HistoricalCatalogPilotTests(unittest.TestCase):
    def fixture(self, root, baseline):
        fixtures.HistoricalPublicationPilotTests().fixture(root, baseline)
        index, records = selected_records(root)
        index = current_catalog(index)
        write_json(baseline, "data/index.json", index)
        write_bytes(baseline, "relatorios.html", current_catalog_html(index).encode())
        write_bytes(baseline, "dashboard.html", b"<html></html>")
        write_bytes(baseline, "report-viewer.html", b"<html></html>")
        for report in index["reports"]:
            write_json(baseline, report["json_path"], {"fixture": 1})
            write_json(baseline, report["series_path"], {"fixture": 1})
        return records

    def test_profiles_preserve_operational_files_and_measure_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root, baseline = Path(temp)/"root", Path(temp)/"base"
            records = self.fixture(root, baseline)
            before = stage_file_hashes(baseline)
            source_before = stage_file_hashes(root)
            for profile, count, html_count in (("monthly", 2, 1), ("monthly_and_year_boundaries", 3, 2)):
                site = Path(temp)/profile
                result = stage_profile(root, baseline, site, records, profile)
                self.assertTrue(result["ok"])
                self.assertEqual(result["selected_individual_snapshots"], count)
                self.assertEqual(result["additional_html_files"], html_count)
                self.assertEqual(result["retention_positions_without_individual_snapshot"], 4-count)
                self.assertEqual(result["verified_catalog_links"], 2+4+3*count)
                self.assertEqual(result["preserved_operational_files"], len(before)-2)
                self.assertIsNone(result["browser"])
                self.assertFalse(result["deployment_authorized"])
                idx = json.loads((site/"data/index.json").read_text())
                self.assertEqual(idx["history_count"], count)
                self.assertNotIn("snapshots", idx["api"])
                self.assertFalse(idx["publication"]["complete_snapshots_api"])
                self.assertEqual(len(list((site/"data/snapshots").rglob("*.json"))), count)
                self.assertIn("não comprova fechamento contábil", (site/"relatorios.html").read_text())
                for relative in before.keys()-{"data/index.json", "relatorios.html"}:
                    self.assertEqual(stage_file_hashes(site)[relative], before[relative])
            self.assertEqual(stage_file_hashes(baseline), before)
            self.assertEqual(stage_file_hashes(root), source_before)

    def test_weekly_catalog_is_explicit_and_oversize_bypass_is_isolated(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root, baseline, site = (Path(temp)/p for p in ("root", "base", "site"))
            self.fixture(root, baseline)
            _, records = selected_records(root, include_weekly=True)
            with self.assertRaisesRegex(ProjectionError, "oversize_measurement_not_allowed"):
                stage_profile(root, baseline, site, records, "monthly", allow_oversize_measurement=True)
            with patch("historical_catalog_pilot.BUDGET", 1):
                result = stage_profile(root, baseline, site, records, WEEKLY_PROFILE,
                                       allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertFalse(result["fits_1gb_planning_budget"])
            self.assertFalse(result["budget_gate_enforced"])
            self.assertFalse(result["deployment_authorized"])
            self.assertEqual(result["selected_individual_snapshots"], 4)
            self.assertEqual(result["retention_positions_without_individual_snapshot"], 0)
            self.assertIn("Seleção semanal provisória", (site/"relatorios.html").read_text())

    def test_full_catalog_labels_and_exact_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root, baseline, site = (Path(temp)/p for p in ("root", "base", "site"))
            self.fixture(root, baseline)
            path = root/"data/retention-plan.json"
            plan = json.loads(path.read_text())
            rows = plan["reports"][0]["retained"]
            rows[0]["reasons"] = ["latest"]
            rows[-1]["reasons"] = ["recent_daily"]
            path.write_text(json.dumps(plan))
            _, records = selected_records(root, include_all_retained=True)
            with self.assertRaisesRegex(ProjectionError, "incomplete_full_retention_profile"):
                stage_profile(root, baseline, site, records[:-1], FULL_RETENTION_PROFILE)
            # The rejected disposable stage is not reused.
            other = Path(temp)/"complete"
            result = stage_profile(root, baseline, other, records, FULL_RETENTION_PROFILE,
                                   allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertEqual(result["selected_individual_snapshots"], 4)
            self.assertEqual(result["retention_positions_without_individual_snapshot"], 0)
            page = (other/"relatorios.html").read_text()
            self.assertIn("Todas as posições do plano de retenção", page)
            self.assertIn("Seleção diária recente", page)
            self.assertIn("Última versão selecionada", page)
            self.assertFalse(result["deployment_authorized"])

    def test_recent_catalog_has_current_snapshot_and_only_window_daily_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            root, baseline, site = (Path(temp)/p for p in ("root", "base", "site"))
            self.fixture(root, baseline)
            path = root/"data/retention-plan.json"
            plan = json.loads(path.read_text())
            rows = plan["reports"][0]["retained"]
            rows[0]["reasons"] = ["latest"]
            rows[2]["reasons"] = ["recent_daily"]
            rows[3]["reasons"] = ["recent_daily"]
            path.write_text(json.dumps(plan))
            _, records = selected_records(root, include_recent_window=True)
            with self.assertRaisesRegex(ProjectionError, "incomplete_recent_current_selection"):
                stage_profile(root, baseline, site, [r for r in records if not r["current"]], RECENT_PROFILE)
            other = Path(temp)/"complete"
            result = stage_profile(root, baseline, other, records, RECENT_PROFILE, allow_oversize_measurement=True)
            self.assertTrue(result["ok"])
            self.assertEqual(result["selected_individual_snapshots"], 3)
            self.assertEqual(result["retention_positions_without_individual_snapshot"], 1)
            page = (other/"relatorios.html").read_text()
            self.assertIn("janela recente de 14 dias", page)
            self.assertIn("Seleção diária na janela experimental", page)
            self.assertNotIn("03/11/2026", page)
            self.assertFalse(result["deployment_authorized"])

    def test_tampered_catalog_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root, baseline, site = (Path(temp)/p for p in ("root", "base", "site"))
            records = self.fixture(root, baseline)
            stage_profile(root, baseline, site, records, "monthly")
            idx = json.loads((site/"data/index.json").read_text())
            rows = [row for row in records if "monthly_close" in row["reasons"]]
            page = (site/"relatorios.html").read_bytes()
            self.assertEqual(verify_catalog(site, idx, rows, page), 12)
            for modified in (page.replace(b'href="dashboard.html"', b'href="https://example.org/"'),
                             page.replace(b"</main>", b"<script></script></main>"),
                             page.replace(b'href="index.html"', b'href="dashboard.html"')):
                with self.assertRaisesRegex(ProjectionError, "catalog_markup_or_link_mismatch"):
                    verify_catalog(site, idx, rows, modified)
            (site/rows[0]["snapshot"]).unlink()
            with self.assertRaisesRegex(ProjectionError, "catalog_(viewer_)?destination_missing"):
                verify_catalog(site, idx, rows, page)

    def test_missing_pair_or_overlap_cannot_create_complete_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            root, baseline, site = (Path(temp)/p for p in ("root", "base", "site"))
            records = self.fixture(root, baseline)
            before = stage_file_hashes(baseline)
            with self.assertRaisesRegex(ProjectionError, "stage_not_isolated"):
                stage_profile(root, baseline, root/"nested", records, "monthly")
            record = next(row for row in records if "year_end_provisional" in row["reasons"])
            (root/record["snapshot"]).unlink()
            with self.assertRaisesRegex(ProjectionError, "snapshot_missing"):
                stage_profile(root, baseline, site, records, "monthly_and_year_boundaries")
            self.assertEqual(stage_file_hashes(baseline), before)


if __name__ == "__main__":
    unittest.main()
