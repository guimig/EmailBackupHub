import hashlib
from pathlib import Path
import tempfile
import unittest

from audit_migration_readiness import inspect_source, route_impact, audit_sources


class MigrationReadinessTests(unittest.TestCase):
    def test_static_features_are_counts_not_payloads(self):
        source = b"""<html><head><style>@import 'https://example.invalid/css';</style>
        <meta http-equiv="refresh" content="1; url=/elsewhere"><base href="/"></head>
        <body onload="example()"><script>example()</script><iframe srcdoc="synthetic"></iframe>
        <img src="https://example.invalid/img" srcset="one.png 1x" style="background:url(local.png)">
        <a href="https://example.invalid/page">A</a><a href="report.html">B</a>
        <a href="java&#x09;script:example()">C</a><img src="data:image/png;base64,AA">
        <!--[if mso]><p>conditional</p><![endif]--><svg></svg></body></html>"""
        counts = inspect_source(source)
        for feature in ("tag_script", "tag_iframe", "tag_base", "tag_svg", "meta_refresh",
                        "event_handler_attribute", "embedded_document_attribute", "multi_resource_attribute",
                        "external_resource_or_action_reference", "external_navigation_reference",
                        "local_navigation_reference", "script_scheme_url", "special_scheme_url",
                        "conditional_comment"):
            self.assertEqual(counts[feature], 1, feature)
        self.assertEqual(counts["css_reference_or_active_construct"], 2)
        self.assertEqual(inspect_source(b'<table><tr><td style="color:red">100,00</td></tr></table>'), {})

    def fixture(self, root):
        current = "emails/teste/teste_03-12-2026.html"
        historical = "emails/teste/teste_03-11-2026.html"
        boundary = "emails/teste/teste_31-12-2025.html"
        digest = hashlib.sha256(b"<p>sample</p>").hexdigest()
        for path in (current, historical, boundary):
            target = root/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"<p>sample</p>")
        index = {"reports": [{"slug": "teste", "html_path": current, "metadata": {"hash_conteudo": digest}}]}
        records = [
            {"source": current, "digest": digest, "snapshot": "data/snapshots/teste/current.json", "reasons": {"monthly_close"}},
            {"source": historical, "digest": digest, "snapshot": "data/snapshots/teste/monthly.json", "reasons": {"monthly_close"}},
            {"source": boundary, "digest": digest, "snapshot": "data/snapshots/teste/boundary.json", "reasons": {"year_end_provisional"}},
        ]
        return index, records

    def test_route_impact_counts_unique_existing_and_missing_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            index, records = self.fixture(Path(temp))
            historical_extra = "emails/teste/teste_01-01-2025.html"
            missing = "emails/teste/teste_02-01-2025.html"
            sources = [row["source"] for row in records]
            snapshots = [row["snapshot"] for row in records]
            tracked = {*sources, *snapshots, historical_extra, "teste.html", "old.html",
                       "data/snapshots/teste/old.json"}
            links = "".join(f'<a href="{path}">X</a>' for path in
                            [*sources, sources[0], historical_extra, missing, "teste.html", "old.html", "dashboard.html"])
            result = route_impact(index, records, tracked, links)
            self.assertTrue(result["complete"])
            self.assertEqual(result["legacy_catalog_unique_source_paths"], 5)
            self.assertEqual(result["legacy_source_paths_not_tracked"], 1)
            self.assertEqual(result["tracked_snapshot_json_paths"], 4)
            for name, expected in (("operational", (1, 3, 4)), ("monthly", (2, 2, 2)),
                                   ("monthly_and_year_boundaries", (3, 1, 1))):
                p = result["profiles"][name]
                self.assertEqual((p["legacy_source_paths_preserved"], p["legacy_existing_source_paths_omitted"],
                                  p["tracked_snapshot_paths_omitted"]), expected)
                self.assertEqual(p["legacy_existing_root_report_paths_omitted"], 1)
                self.assertFalse(p["legacy_http_availability_verified"])
            tracked.remove(snapshots[2])
            self.assertFalse(route_impact(index, records, tracked, links)["complete"])

    def test_audit_requires_original_hash_and_never_writes_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index, records = self.fixture(root)
            before = {p: p.read_bytes() for p in root.rglob("*.html")}
            result = audit_sources(root, index, records)
            self.assertEqual([p["files_scanned"] for p in result.values()], [1, 2, 3])
            self.assertTrue(all(p["complete"] for p in result.values()))
            self.assertEqual({p: p.read_bytes() for p in before}, before)
            (root/records[2]["source"]).write_text("<script>synthetic</script>")
            result = audit_sources(root, index, records)
            self.assertTrue(result["monthly"]["complete"])
            self.assertFalse(result["monthly_and_year_boundaries"]["complete"])
            self.assertEqual(result["monthly_and_year_boundaries"]["errors"], {"source_hash_mismatch": 1})


if __name__ == "__main__":
    unittest.main()
