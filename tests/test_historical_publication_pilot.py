import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from historical_publication_pilot import (
    RECENT_PROFILE, RECENT_WINDOW_DAYS, profile_includes, selected_records,
    materialization_patterns, measure_profiles, ProjectionError,
)
from publication_candidate import mask_html


class HistoricalPublicationPilotTests(unittest.TestCase):
    def fixture(self, root, site):
        def put(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        slug = "teste"
        raw = b"<html><p>synthetic</p></html>"
        digest = hashlib.sha256(raw).hexdigest()
        generated = "2026-12-03T08:00:00-03:00"
        retained, cache = [], {}
        for iso, reasons in (("2026-12-03", ["latest", "monthly_close"]),
                             ("2025-12-31", ["year_end_provisional"]),
                             ("2026-11-03", ["monthly_close"]),
                             ("2026-11-20", ["weekly"])):
            name = "-".join(reversed(iso.split("-")))
            source = f"emails/{slug}/{slug}_{name}.html"
            snapshot = f"data/snapshots/{slug}/{iso}-{digest[:12]}.json"
            meta = {"hash_conteudo": digest, "fonte_email_uid": 999}
            doc = {"slug": slug, "date_iso": iso, "html_path": source,
                   "title": "Synthetic 2026", "parser_version": "fixture",
                   "metadata": meta, "columns": ["Valor"], "rows": [{"Valor": "100,00"}],
                   "totals": [], "row_types": [], "metrics": {"saldo": 100}}
            retained.append({"path": source, "date_iso": iso, "closing_date_iso": iso, "reasons": reasons})
            cache[source] = {"slug": slug, "date_iso": iso, "content_hash": digest,
                             "parser_version": "fixture", "snapshot_path": snapshot}
            put(root/source, raw)
            put(root/snapshot, doc)
            if "latest" in reasons:
                current = {**doc, "json_path": "data/reports/teste.json",
                           "series_path": "data/series/teste.json"}
                put(site/source, mask_html(raw))
        put(root/"data/index.json", {"generated_at": generated, "history_count": 4, "reports": [current]})
        put(root/"data/retention-plan.json", {"generated_at": generated, "summary": {"retained_files": 4},
            "reports": [{"slug": slug, "retained_files": 4, "retained": retained}]})
        put(root/"data/cache-index.json", cache)
        put(root/"data/series/teste.json", {"slug": slug, "series_date_basis": "report_extraction",
            "series_min_date": "2026-01-01", "omitted_before_min_date": 1,
            "series": [{"date_iso": x["date_iso"], "hash_conteudo": digest}
                       for x in retained if x["date_iso"] >= "2026-01-01"]})
        put(site/"index.html", b"baseline")
        return cache, retained

    def test_projection_counts_current_once_and_preserves_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            cache, retained = self.fixture(root, site)
            _, records = selected_records(root)
            self.assertEqual(len(records), 3)
            paths = materialization_patterns(root)
            self.assertEqual(len(paths), 6)
            self.assertNotIn("/" + retained[-1]["path"], paths)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            baseline = {p: p.read_bytes() for p in site.rglob("*") if p.is_file()}
            result = measure_profiles(root, site, records)
            self.assertTrue(result["ok"])
            monthly = result["profiles"]["monthly"]
            wider = result["profiles"]["monthly_and_year_boundaries"]
            self.assertEqual((monthly["selected"], monthly["additional_html_files"], monthly["snapshot_files"]), (2, 1, 2))
            self.assertEqual((wider["selected"], wider["additional_html_files"], wider["snapshot_files"]), (3, 2, 3))
            self.assertEqual(wider["projected_total_before_catalog"], result["operational_variant_bytes"]
                             + wider["html_masked_additional"] + wider["snapshot_masked"])
            self.assertEqual(wider["snapshot_content_masked"], 3)
            self.assertEqual(result["historical_files_written"], 0)
            self.assertEqual({p: p.read_bytes() for p in root.rglob("*") if p.is_file()}, before)
            self.assertEqual({p: p.read_bytes() for p in site.rglob("*") if p.is_file()}, baseline)

    def test_weekly_selection_is_opt_in_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            cache, retained = self.fixture(root, site)
            plan_path = root/"data/retention-plan.json"
            plan = json.loads(plan_path.read_text())
            plan["reports"][0]["retained"][0]["reasons"].append("weekly")
            plan_path.write_text(json.dumps(plan))
            _, standard = selected_records(root)
            _, expanded = selected_records(root, include_weekly=True)
            self.assertEqual(len(standard), 3)
            self.assertEqual(len(expanded), 4)
            self.assertEqual(len({r["snapshot"] for r in expanded}), 4)
            paths = materialization_patterns(root, include_weekly=True)
            self.assertEqual(len(paths), 8)
            self.assertIn("/" + retained[-1]["path"], paths)
            self.assertIn("/" + cache[retained[-1]["path"]]["snapshot_path"], paths)
            self.assertNotIn("/" + retained[-1]["path"], materialization_patterns(root))

    def test_full_selection_includes_daily_and_latest_and_rejects_unknown_reason(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            cache, retained = self.fixture(root, site)
            plan_path = root/"data/retention-plan.json"
            plan = json.loads(plan_path.read_text())
            rows = plan["reports"][0]["retained"]
            rows[0]["reasons"] = ["latest"]
            rows[-1]["reasons"] = ["recent_daily"]
            plan_path.write_text(json.dumps(plan))
            _, weekly = selected_records(root, include_weekly=True)
            _, full = selected_records(root, include_all_retained=True)
            self.assertEqual(len(weekly), 2)
            self.assertEqual(len(full), 4)
            self.assertEqual(len({r["snapshot"] for r in full}), 4)
            self.assertEqual(len(materialization_patterns(root, include_all_retained=True)), 8)
            self.assertIn("/" + cache[retained[0]["path"]]["snapshot_path"],
                          materialization_patterns(root, include_all_retained=True))
            rows[-1]["reasons"].append("unrecognized")
            plan_path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ProjectionError, "unknown_full_retention_reason"):
                selected_records(root, include_all_retained=True)

    def test_recent_selection_preserves_weekly_and_uses_each_report_extraction(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            cache, retained = self.fixture(root, site)
            plan_path = root/"data/retention-plan.json"
            plan = json.loads(plan_path.read_text())
            rows = plan["reports"][0]["retained"]
            rows[0]["reasons"] = ["latest"]
            rows[2]["reasons"] = ["recent_daily"]
            rows[3]["reasons"] = ["recent_daily"]
            plan_path.write_text(json.dumps(plan))
            _, recent = selected_records(root, include_recent_window=True)
            self.assertEqual({r["source"] for r in recent}, {retained[i]["path"] for i in (0, 1, 3)})
            self.assertEqual(len(materialization_patterns(root, include_recent_window=True)), 6)
            self.assertIn("/" + cache[retained[0]["path"]]["snapshot_path"],
                          materialization_patterns(root, include_recent_window=True))
            self.assertNotIn("/" + retained[2]["path"], materialization_patterns(root, include_recent_window=True))
            _, full = selected_records(root, include_all_retained=True)
            self.assertEqual(len(full), 4)
        dates = {"a": "2026-12-03", "b": "2026-11-20"}
        record = {"slug": "a", "date_iso": "2026-11-19", "current": False, "reasons": {"recent_daily"}}
        self.assertEqual(RECENT_WINDOW_DAYS, 14)
        self.assertFalse(profile_includes(RECENT_PROFILE, record, current_dates=dates))
        self.assertTrue(profile_includes(RECENT_PROFILE, {**record, "date_iso": "2026-11-20"}, current_dates=dates))
        self.assertTrue(profile_includes(RECENT_PROFILE, {**record, "slug": "b"}, current_dates=dates))
        self.assertTrue(profile_includes(RECENT_PROFILE, {**record, "reasons": {"weekly"}}, current_dates=dates))
        with self.assertRaisesRegex(ProjectionError, "recent_window_future_source"):
            profile_includes(RECENT_PROFILE, {**record, "date_iso": "2026-12-04"}, current_dates=dates)

    def test_missing_snapshot_is_not_budget_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            self.fixture(root, site)
            _, records = selected_records(root)
            record = next(x for x in records if "year_end_provisional" in x["reasons"])
            (root/record["snapshot"]).unlink()
            result = measure_profiles(root, site, records)
            self.assertFalse(result["ok"])
            self.assertTrue(result["profiles"]["monthly"]["projection_complete"])
            wider = result["profiles"]["monthly_and_year_boundaries"]
            self.assertEqual(wider["errors"], {"snapshot_missing": 1})
            self.assertIsNone(wider["fits_1gb_before_catalog"])
            self.assertIsNone(wider["projected_total_before_catalog"])

    def test_full_hash_not_only_prefix_and_source_hash_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            self.fixture(root, site)
            _, records = selected_records(root)
            record = next(x for x in records if "year_end_provisional" in x["reasons"])
            path = root/record["snapshot"]
            doc = json.loads(path.read_text())
            digest = doc["metadata"]["hash_conteudo"]
            doc["metadata"]["hash_conteudo"] = digest[:12] + ("0" if digest[12] != "0" else "1") + digest[13:]
            path.write_text(json.dumps(doc))
            result = measure_profiles(root, site, records)
            self.assertEqual(result["profiles"]["monthly_and_year_boundaries"]["errors"],
                             {"snapshot_identity_or_structure_mismatch": 1})
            (root/record["source"]).write_text("changed")
            result = measure_profiles(root, site, records)
            self.assertEqual(result["profiles"]["monthly_and_year_boundaries"]["errors"], {"source_hash_mismatch": 1})

    def test_path_escape_and_invalid_generation_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            cache, retained = self.fixture(root, site)
            path = root/"data/cache-index.json"
            cache[retained[0]["path"]]["snapshot_path"] = "../escape.json"
            path.write_text(json.dumps(cache))
            with self.assertRaisesRegex(ProjectionError, "invalid_or_duplicate_snapshot"):
                materialization_patterns(root)
            self.fixture(root, site)
            path = root/"data/retention-plan.json"
            plan = json.loads(path.read_text())
            plan["generated_at"] = "other"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ProjectionError, "invalid_plan_or_cache"):
                selected_records(root)

    def test_independent_generation_timestamps_match_by_series_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            self.fixture(root, site)
            path = root/"data/retention-plan.json"
            plan = json.loads(path.read_text())
            # Either artifact can keep its previous timestamp if unchanged.
            for stamp in ("2026-12-02T08:00:00-03:00", "2026-12-04T08:00:00-03:00"):
                plan["generated_at"] = stamp
                path.write_text(json.dumps(plan))
                _, records = selected_records(root)
                self.assertEqual(len(records), 3)
            plan["generated_at"] = "2026-12-04T08:00:00"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ProjectionError, "invalid_plan_or_cache"):
                selected_records(root)

    def test_series_identity_and_omission_count_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            self.fixture(root, site)
            path = root/"data/series/teste.json"
            original = json.loads(path.read_text())
            for failure in ("same_count_wrong_hash", "same_count_wrong_date", "omitted_count"):
                changed = json.loads(json.dumps(original))
                if failure == "same_count_wrong_hash":
                    digest = changed["series"][0]["hash_conteudo"]
                    changed["series"][0]["hash_conteudo"] = digest[:12] + ("0" if digest[12] != "0" else "1") + digest[13:]
                elif failure == "same_count_wrong_date":
                    changed["series"][0]["date_iso"] = "2026-11-04"
                else:
                    changed["omitted_before_min_date"] = 0
                path.write_text(json.dumps(changed))
                with self.subTest(failure=failure), self.assertRaisesRegex(ProjectionError, "series_selection_mismatch"):
                    selected_records(root)

    def test_baseline_overlap_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"root", Path(temp)/"site"
            self.fixture(root, site)
            _, records = selected_records(root)
            with self.assertRaisesRegex(ProjectionError, "baseline_not_isolated"):
                measure_profiles(root, root/"nested", records)


if __name__ == "__main__":
    unittest.main()
