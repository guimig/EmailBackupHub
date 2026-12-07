"""Nested coverage, overlap integrity and marginal cost on synthetic metadata."""
import unittest

from compare_passive_profiles import marginal_cost, verify_overlap
from historical_publication_pilot import ProjectionError


class CompareProfilesTests(unittest.TestCase):
    def test_shared_identity(self):
        monthly = {"views": {"a": {"hash": "a"}}, "current": {"current"},
                   "snapshots": {"s1"}, "docs": {"current": "c", "s1": "one"}}
        expanded = {"views": {**monthly["views"], "b": {"hash": "b"}},
                    "current": {"current"}, "snapshots": {"s1", "s2"},
                    "docs": {**monthly["docs"], "s2": "two"}}
        self.assertEqual(verify_overlap(monthly, expanded)["shared_document_hashes_equal"], 2)
        with self.assertRaisesRegex(ProjectionError, "overlapping_identity_changed"):
            verify_overlap(monthly, {**expanded, "docs": {**expanded["docs"], "s1": "changed"}})
        with self.assertRaisesRegex(ProjectionError, "profiles_not_nested"):
            verify_overlap(monthly, {**expanded, "snapshots": {"s2"}})

    def test_marginal_cost(self):
        monthly = {"retention_selected_positions": 100, "current_reports": 10,
                   "individual_snapshots": 20, "source_representations": 25,
                   "passive_file_bytes": 1000, "passive_simulated_gzip_bytes": 500}
        expanded = {**monthly, "individual_snapshots": 30, "source_representations": 33,
                    "passive_file_bytes": 1600, "passive_simulated_gzip_bytes": 700}
        result = marginal_cost(monthly, expanded)
        self.assertEqual(result["additional_individual_snapshots"], 10)
        self.assertEqual(result["additional_coverage_pct_points"], 10)
        self.assertEqual(result["average_marginal_file_bytes_per_additional_snapshot"], 60)
        self.assertEqual(result["additional_simulated_gzip_bytes"], 200)
        self.assertIsNone(marginal_cost(monthly, monthly)["average_marginal_file_bytes_per_additional_snapshot"])
        with self.assertRaisesRegex(ProjectionError, "incomparable_profile_measurements"):
            marginal_cost(monthly, {**expanded, "retention_selected_positions": 99})


if __name__ == "__main__":
    unittest.main()
