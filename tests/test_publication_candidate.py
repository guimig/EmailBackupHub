import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from dashboard_summary import build_dashboard_core, compact_report
from publication_candidate import prepare_candidate, source_patterns, mask_html, catalog, redact_json, package_footprint, audit_root_html_equivalence, prepare_access_variant, stage_file_hashes, verify_access_page, access_page_html

# Synthetic fixture only; never copies personal data from repository reports.
CPF = "529.982.247-25"
MASK = "***.982.247-**"


class PublicationCandidateTests(unittest.TestCase):
    def fixture(self, root, slug="teste"):
        def put(path, value):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(value, dict):
                value = json.dumps(value, ensure_ascii=False)
            target.write_text(value, encoding="utf-8")
        source = f"emails/{slug}/{slug}_28-11-2026.html"
        raw = f"<html><table><tr><td>CPF {CPF}</td><td>1.234,56</td></tr></table></html>"
        digest = hashlib.sha256(raw.encode()).hexdigest()
        metadata = {"hash_conteudo": digest, "fonte_email_uid": "1234"}
        current = {"slug": slug, "date_iso": "2026-11-28", "title": "Teste", "date": "28/11/2026",
                   "html_path": source, "json_path": f"data/reports/{slug}.json",
                   "series_path": f"data/series/{slug}.json", "metadata": metadata}
        doc = {**current, "columns":["Obs", "Valor"], "rows":[{"Obs": CPF, "Valor": "1.234,56"}],
               "metrics":{"saldo":1234.56}, "totals":[{"values":{"Valor":1234.56}}], "row_types":[]}
        index = {"schema_version": "1.0", "generated_at": "2026-11-28T08:00:00-03:00", "history_count": 8,
                 "api":{"snapshots":"data/snapshots/<slug>/<date>.json"}, "reports":[current]}
        put(source, raw)
        put(f"{slug}.html", raw)
        put("index.html", "<html><a href='dashboard.html'>Painel</a></html>")
        put("dashboard.html", "<html></html>")
        put("report-viewer.html", "<html></html>")
        put("relatorios.html", '<a href="emails/teste/old.html">Antigo</a>')
        put("assets/css/dashboard.css", "body{margin:0}")
        put("assets/js/dashboard.js", "'use strict';")
        put("data/index.json", index)
        series = {"slug": slug, "series":[{"date_iso":"2026-11-28","hash_conteudo":digest,"metrics":{"saldo":1234.56}}]}
        put(f"data/reports/{slug}.json", doc)
        put(f"data/series/{slug}.json", series)
        put("data/dashboard-summary.json", {"schema_version":index["schema_version"],"summary_version":"1",
                                           "generated_at":index["generated_at"],"reports":{slug:compact_report(doc, series)}})
        put("data/search-index.json", {"schema_version":index["schema_version"],"documents":[{**current, "text":CPF}]})
        put("data/report-definitions.json", {"reports":{}})
        put("data/source-map.json", {source:"1234"})
        put("data/snapshots/teste/old.json", {"obs":CPF})
        put("emails/teste/old.html", CPF)
        return index, doc, source

    def test_current_candidate_preserves_financial_values_and_omits_legacy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            out = Path(temp) / "site"
            index, doc, source = self.fixture(root)
            self.assertEqual(source_patterns(root), ["/" + source])
            result = prepare_candidate(root, out)
            self.assertTrue(result["technical_gate_passed"])
            self.assertFalse(result["deployment_authorized"])
            self.assertEqual(result["report_count"], 1)
            self.assertFalse(result["dashboard_core_verified"])
            self.assertFalse(result["search_source_hashes_verified"])
            self.assertFalse((out/"data/dashboard-core.json").exists())
            self.assertEqual(result["html_files_with_masking"], 2)
            self.assertEqual(result["files_with_recognized_identifiers"], 0)
            published = json.loads((out/"data/reports/teste.json").read_text())
            self.assertEqual(published["metrics"], doc["metrics"])
            self.assertEqual(published["rows"][0], {"Obs": MASK,"Valor":"1.234,56"})
            self.assertIsNone(published["metadata"]["fonte_email_uid"])
            self.assertEqual(published["metadata"]["hash_conteudo"], doc["metadata"]["hash_conteudo"])
            self.assertEqual(published["publication_source"]["candidate_html_sha256"],
                             hashlib.sha256((out/source).read_bytes()).hexdigest())
            pindex = json.loads((out/"data/index.json").read_text())
            self.assertEqual(pindex["history_count"], 0)
            self.assertEqual(pindex["archive_history_count"], 8)
            self.assertNotIn("snapshots", pindex["api"])
            self.assertFalse((out/"data/source-map.json").exists())
            self.assertFalse((out/"data/snapshots").exists())
            self.assertFalse((out/"emails/teste/old.html").exists())
            self.assertIn("não estão incluídas", (out/"relatorios.html").read_text())
            self.assertIn(CPF, (root/source).read_text())
            self.assertNotIn(CPF, (out/source).read_text())

    def test_versioned_search_and_core_preserve_source_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root, out = Path(temp)/"repo", Path(temp)/"site"
            slug = "provisionamentos"
            index, doc, _ = self.fixture(root, slug)
            index["search_version"] = "1"
            summary = json.loads((root/"data/dashboard-summary.json").read_text())
            search = json.loads((root/"data/search-index.json").read_text())
            search["search_version"] = "1"
            search["documents"][0]["hash_conteudo"] = doc["metadata"]["hash_conteudo"]
            (root/"data/index.json").write_text(json.dumps(index))
            (root/"data/search-index.json").write_text(json.dumps(search))
            source_core = build_dashboard_core(index, summary)
            (root/"data/dashboard-core.json").write_text(json.dumps(source_core))
            result = prepare_candidate(root, out)
            self.assertTrue(result["technical_gate_passed"])
            self.assertTrue(result["dashboard_core_verified"])
            self.assertTrue(result["search_source_hashes_verified"])
            candidate_core = json.loads((out/"data/dashboard-core.json").read_text())
            candidate_index = json.loads((out/"data/index.json").read_text())
            candidate_summary = json.loads((out/"data/dashboard-summary.json").read_text())
            self.assertEqual(candidate_core, build_dashboard_core(candidate_index, candidate_summary))
            self.assertEqual(candidate_core["reports"][slug]["metrics"], doc["metrics"])
            self.assertEqual(json.loads((root/"data/dashboard-core.json").read_text()), source_core)
            self.assertNotIn(CPF, (out/"data/search-index.json").read_text())
            self.assertEqual(json.loads((out/"data/search-index.json").read_text())["documents"][0]["hash_conteudo"],
                             doc["metadata"]["hash_conteudo"])

    def test_wrong_core_and_versioned_search_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"repo"
            index, doc, _ = self.fixture(root, "provisionamentos")
            summary = json.loads((root/"data/dashboard-summary.json").read_text())
            core = build_dashboard_core(index, summary)
            core["reports"]["provisionamentos"]["metrics"]["saldo"] = 0
            (root/"data/dashboard-core.json").write_text(json.dumps(core))
            with self.assertRaisesRegex(ValueError, "core disagrees"):
                prepare_candidate(root, Path(temp)/"bad-core")
            (root/"data/dashboard-core.json").unlink()
            search = json.loads((root/"data/search-index.json").read_text())
            search["search_version"] = "1"
            search["documents"][0]["hash_conteudo"] = "0"*64
            (root/"data/search-index.json").write_text(json.dumps(search))
            with self.assertRaisesRegex(ValueError, "Search entry"):
                prepare_candidate(root, Path(temp)/"bad-search")
            search["documents"][0]["hash_conteudo"] = doc["metadata"]["hash_conteudo"]
            search["documents"].append(dict(search["documents"][0]))
            (root/"data/search-index.json").write_text(json.dumps(search))
            with self.assertRaisesRegex(ValueError, "coverage"):
                prepare_candidate(root, Path(temp)/"duplicate-search")

    def test_unsafe_path_and_source_hash_mismatch_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/"repo"
            index, _, source = self.fixture(root)
            index["reports"][0]["html_path"] = "../secret.html"
            (root/"data/index.json").write_text(json.dumps(index))
            with self.assertRaises(ValueError):
                catalog(root)
            self.fixture(root)
            (root/source).write_text("changed")
            with self.assertRaisesRegex(ValueError, "does not match"):
                prepare_candidate(root, Path(temp)/"site")

    def test_encoded_residual_identifier_blocks_html(self):
        with self.assertRaisesRegex(ValueError, "Residual"):
            mask_html(("CPF &#53;" + CPF[1:]).encode())

    def test_uid_mask_keeps_numbers_elsewhere(self):
        self.assertEqual(redact_json({"saldo":0,"metadata":{"fonte_email_uid":5}}),
                         {"saldo":0,"metadata":{"fonte_email_uid":None}})

    def test_package_footprint_is_deterministic_and_never_persisted(self):
        with tempfile.TemporaryDirectory() as temp:
            site = Path(temp)
            (site/"data").mkdir()
            (site/"dashboard.html").write_bytes(b"x"*8192)
            (site/"data/index.json").write_bytes(b'{"test":true}')
            before = sorted(p.relative_to(site).as_posix() for p in site.rglob("*"))
            result = package_footprint(site)
            self.assertEqual(result, package_footprint(site))
            self.assertEqual(result["files"], 2)
            self.assertEqual(result["file_bytes"], 8192+len(b'{"test":true}'))
            self.assertGreaterEqual(result["tar_bytes"], result["file_bytes"])
            self.assertGreater(result["gzip_bytes"], 0)
            self.assertLess(result["gzip_bytes"], result["tar_bytes"])
            self.assertEqual(result["groups"]["root_html"], {"files":1,"bytes":8192})
            self.assertEqual(sum(v["bytes"] for v in result["groups"].values()), result["file_bytes"])
            self.assertFalse(result["package_persisted"])
            self.assertEqual(before, sorted(p.relative_to(site).as_posix() for p in site.rglob("*")))

    def test_package_footprint_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            site = Path(temp)/"site"
            site.mkdir()
            other = Path(temp)/"outside"
            other.write_bytes(b"must not be read")
            (site/"link").symlink_to(other)
            with self.assertRaisesRegex(ValueError, "Unsafe candidate entry"):
                package_footprint(site)

    def test_root_html_equivalence_exact_footer_and_different(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"repo", Path(temp)/"site"
            _, _, source = self.fixture(root)
            prepare_candidate(root, site)
            current = site/source
            alias = site/"teste.html"
            data = current.read_text(encoding="utf-8")
            result = audit_root_html_equivalence(site)
            self.assertEqual(result["groups"]["identical"]["files"], 1)
            self.assertEqual(result["raw_byte_ceiling_before_alias_overhead"], alias.stat().st_size)
            self.assertFalse(result["relative_resources_and_browser_behavior_verified"])
            self.assertFalse(result["deployment_authorized"])
            footer = (
                '\n        <div style="margin-top: 40px; color: #8b949e; border-top: 1px solid #30363d; padding-top: 20px;">\n'
                '            <p>Relatório gerado em: 28/11/2026</p>\n'
                '        </div>\n        '
            )
            alias.write_bytes((data + footer).replace("\n", "\r\n").encode("utf-8"))
            before = alias.read_bytes()
            result = audit_root_html_equivalence(site)
            self.assertEqual(result["groups"]["generated_footer"]["files"], 1)
            self.assertEqual(result["content_match_files"], 1)
            self.assertEqual(alias.read_bytes(), before)
            alias.write_text(data + footer.replace("28/11/2026", "27/11/2026"), encoding="utf-8")
            result = audit_root_html_equivalence(site)
            self.assertEqual(result["groups"]["different"]["files"], 1)
            self.assertEqual(result["raw_byte_ceiling_before_alias_overhead"], 0)
            alias.write_text(data.replace("1.234,56", "9.999,00") + footer, encoding="utf-8")
            self.assertEqual(audit_root_html_equivalence(site)["groups"]["different"]["files"], 1)

    def test_root_html_equivalence_requires_date_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"repo", Path(temp)/"site"
            self.fixture(root)
            prepare_candidate(root, site)
            path = site/"data/index.json"
            index = json.loads(path.read_text(encoding="utf-8"))
            for bad_date in ("2026-11-27", "20261128", "invalid", None):
                with self.subTest(date=bad_date):
                    index["reports"][0]["date_iso"] = bad_date
                    path.write_text(json.dumps(index), encoding="utf-8")
                    result = audit_root_html_equivalence(site)
                    self.assertEqual(result["groups"]["date_unverified"]["files"], 1)
                    self.assertEqual(result["content_match_files"], 0)
                    self.assertEqual(result["raw_byte_ceiling_before_alias_overhead"], 0)

    def test_access_variant_changes_only_eligible_root_and_preserves_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site, variant = (Path(temp)/name for name in ("repo", "site", "variant"))
            _, _, source = self.fixture(root)
            prepare_candidate(root, site)
            before = stage_file_hashes(site)
            result, sample = prepare_access_variant(site, variant)
            self.assertEqual(sample, "teste")
            self.assertEqual(result["access_pages"], 1)
            self.assertEqual(result["verified_routes"], 1)
            self.assertTrue(result["baseline_unchanged"])
            self.assertFalse(result["deployment_authorized"])
            self.assertFalse(result["same_presentation_print_or_download_contract_verified"])
            after = stage_file_hashes(variant)
            self.assertEqual(set(after), set(before))
            self.assertEqual({p for p in before if before[p] != after[p]}, {"teste.html"})
            self.assertEqual(stage_file_hashes(site), before)
            page = (variant/"teste.html").read_text(encoding="utf-8")
            self.assertIn('datetime="2026-11-28"', page)
            self.assertIn('href="' + source + '"', page)
            self.assertIn('report-viewer.html?report=data%2Freports%2Fteste.json', page)
            self.assertNotIn("<script", page)
            self.assertNotIn("<iframe", page)
            self.assertNotIn(CPF, page)
            self.assertIn(CPF, (root/source).read_text(encoding="utf-8"))

    def test_access_variant_retains_divergent_and_unverified_pairs(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"repo", Path(temp)/"site"
            self.fixture(root)
            prepare_candidate(root, site)
            root_html = site/"teste.html"
            root_html.write_text("different content", encoding="utf-8")
            for kind in ("different", "date"):
                if kind == "date":
                    idx = json.loads((site/"data/index.json").read_text())
                    idx["reports"][0]["date_iso"] = "2026-11-27"
                    (site/"data/index.json").write_text(json.dumps(idx))
                out = Path(temp)/kind
                result, sample = prepare_access_variant(site, out)
                self.assertIsNone(sample)
                self.assertEqual(result["access_pages"], 0)
                self.assertEqual(result["unmodified_root_reports"], 1)
                self.assertEqual(stage_file_hashes(site), stage_file_hashes(out))

    def test_access_page_escapes_title_and_rejects_active_or_missing_links(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"repo", Path(temp)/"site"
            self.fixture(root)
            prepare_candidate(root, site)
            report = catalog(site)["reports"][0]
            report["title"] = '<script>alert(1)</script> & "Teste"'
            payload = access_page_html(report)
            self.assertIn(b"&lt;script&gt;", payload)
            verify_access_page(site, report, payload)
            for unsafe in (payload.replace(b"</main>", b"<script></script></main>"),
                           payload.replace(b'href="dashboard.html"', b'href="https://example.org/"'),
                           payload.replace(b'id="access-source"', b'id="access-source" onclick="alert(1)"')):
                with self.assertRaisesRegex(ValueError, "Invalid static access page"):
                    verify_access_page(site, report, unsafe)
            (site/report["json_path"]).unlink()
            with self.assertRaisesRegex(ValueError, "destination unavailable"):
                verify_access_page(site, report, payload)

    def test_access_variant_rejects_source_and_overlapping_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root, site = Path(temp)/"repo", Path(temp)/"site"
            self.fixture(root)
            with self.assertRaisesRegex(ValueError, "disposable operational candidate"):
                prepare_access_variant(root, site)
            prepare_candidate(root, site)
            with self.assertRaisesRegex(ValueError, "separate"):
                prepare_access_variant(site, site/"nested")

    def test_stage_cannot_overwrite_repo(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root)
            with self.assertRaises(ValueError):
                prepare_candidate(root, root/"site")


if __name__ == "__main__":
    unittest.main()
