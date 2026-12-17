"""
Phase 3B — Historical Case Intelligence, KNN Retrieval, Solution Reuse & Lifecycle Feedback Tests.
Uses isolated temporary SQLite databases so backend/data/printtrace.db is never mutated.
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from case_lifecycle import HistoricalCaseRepository
from history_matcher import (
    SimilarityThresholds,
    investigate_with_historical_reuse,
    match_historical_cases,
)


def _base_history_fixture():
    return [
        {
            "case_code": "HIST-001",
            "batch_code": "PT-901",
            "defect_type": "Cracking",
            "defect_detected": True,
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": 158.0,
            "curing_time_sec": 60.0,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120.0,
            "ambient_humidity_pct": 55.0,
            "print_speed_m_min": 12.0,
            "action_taken": "Raise oven to 170C and extend curing time to 95s",
            "outcome_status": "resolved",
            "is_trusted_reference": True,
        },
        {
            "case_code": "HIST-002",
            "batch_code": "PT-902",
            "defect_type": "Cracking",
            "defect_detected": True,
            "ink_type": "Silicone Ink",
            "fabric_type": "Polyester",
            "temperature_c": 185.0,
            "curing_time_sec": 130.0,
            "printing_pressure_bar": 3.8,
            "mesh_count": 180.0,
            "ambient_humidity_pct": 40.0,
            "print_speed_m_min": 15.0,
            "action_taken": "Lower dryer temp to 165C for silicone",
            "outcome_status": "resolved",
            "is_trusted_reference": True,
        },
    ]


class TestHistoricalCaseIntelligence(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="pt_hist_"))
        self.db_path = self.tmp_dir / "test_history.db"

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_1_exact_historical_match_reuses_solution_with_safety_checks(self):
        query = {
            "defect_type": "Cracking",
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": 158.0,
            "curing_time_sec": 60.0,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120.0,
            "ambient_humidity_pct": 55.0,
            "print_speed_m_min": 12.0,
        }
        res = investigate_with_historical_reuse(query, _base_history_fixture())
        self.assertEqual(res["reference_mode"], "trusted_historical_reuse")
        self.assertTrue(res["safety_checks_executed"])
        self.assertGreaterEqual(len(res["safety_verification_tests"]), 1)
        ref = res["reused_solution_reference"]
        self.assertIsNotNone(ref)
        assert ref is not None
        self.assertEqual(ref["source_case_code"], "HIST-001")
        self.assertGreaterEqual(ref["similarity_pct"], 95.0)
        self.assertIn("does not prove the same root cause", ref["causation_disclaimer"].lower())

    def test_2_similar_historical_match_above_threshold(self):
        query = {
            "defect_type": "Cracking",
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": 160.0,
            "curing_time_sec": 64.0,
            "printing_pressure_bar": 2.6,
            "mesh_count": 120.0,
            "ambient_humidity_pct": 56.0,
            "print_speed_m_min": 12.0,
        }
        res = investigate_with_historical_reuse(
            query,
            _base_history_fixture(),
            thresholds=SimilarityThresholds(min_match_pct=60.0, trusted_reuse_pct=80.0),
        )
        self.assertEqual(res["reference_mode"], "trusted_historical_reuse")
        ref = res["reused_solution_reference"]
        self.assertIsNotNone(ref)
        assert ref is not None
        self.assertEqual(ref["source_case_code"], "HIST-001")
        self.assertGreaterEqual(ref["similarity_pct"], 80.0)

    def test_3_low_similarity_case_falls_back_to_fresh_investigation(self):
        query = {
            "defect_type": "Cracking",
            "ink_type": "Discharge Ink",
            "fabric_type": "Linen Blend",
            "temperature_c": 140.0,
            "curing_time_sec": 40.0,
            "printing_pressure_bar": 1.4,
            "mesh_count": 70.0,
            "ambient_humidity_pct": 85.0,
            "print_speed_m_min": 18.0,
        }
        res = investigate_with_historical_reuse(
            query,
            _base_history_fixture(),
            thresholds=SimilarityThresholds(min_match_pct=65.0, trusted_reuse_pct=85.0),
        )
        self.assertEqual(res["reference_mode"], "fresh_investigation_only")
        self.assertIsNone(res["reused_solution_reference"])
        self.assertGreaterEqual(len(res["fresh_investigation"]["confirmed_causes"]), 1)

    def test_4_unresolved_or_untrusted_historical_case_is_never_reused(self):
        unresolved_history = [
            {
                "case_code": "HIST-UNRES",
                "batch_code": "PT-950",
                "defect_type": "Cracking",
                "defect_detected": True,
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 158.0,
                "curing_time_sec": 60.0,
                "printing_pressure_bar": 2.5,
                "mesh_count": 120.0,
                "ambient_humidity_pct": 55.0,
                "print_speed_m_min": 12.0,
                "action_taken": "Unverified trial adjustment",
                "outcome_status": "unresolved",
                "is_trusted_reference": False,
            }
        ]
        query = {
            "defect_type": "Cracking",
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": 158.0,
            "curing_time_sec": 60.0,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120.0,
            "ambient_humidity_pct": 55.0,
            "print_speed_m_min": 12.0,
        }
        res = investigate_with_historical_reuse(query, unresolved_history)
        self.assertEqual(res["reference_mode"], "fresh_investigation_only")
        self.assertIsNone(res["reused_solution_reference"])
        self.assertEqual(res["historical_retrieval"]["trusted_candidates"], [])

    def test_5_invalid_production_parameters_handled_safely_with_penalty(self):
        bad_query = {
            "defect_type": "Cracking",
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": "bad_temp",
            "curing_time_sec": -20,
            "printing_pressure_bar": None,
            "mesh_count": float("nan"),
            "ambient_humidity_pct": 140,
            "print_speed_m_min": "",
        }
        retrieval = match_historical_cases(bad_query, _base_history_fixture())
        self.assertEqual(len(retrieval["query_parameter_issues"]), 6)
        self.assertEqual(retrieval["trusted_candidates"], [])
        self.assertLess(retrieval["similar_batches"][0]["similarity_pct"], 80.0)

    def test_6_different_defect_category_returns_zero_cross_defect_matches(self):
        query = {
            "defect_type": "Bleeding",
            "ink_type": "Reactive Ink",
            "fabric_type": "Cotton",
            "temperature_c": 158.0,
            "curing_time_sec": 60.0,
            "printing_pressure_bar": 3.6,
            "mesh_count": 120.0,
            "ambient_humidity_pct": 78.0,
            "print_speed_m_min": 12.0,
        }
        # _base_history_fixture only has Cracking cases
        res = investigate_with_historical_reuse(query, _base_history_fixture())
        self.assertEqual(res["historical_retrieval"]["recurring_count"], 0)
        self.assertEqual(res["historical_retrieval"]["similar_batches"], [])
        self.assertEqual(res["reference_mode"], "fresh_investigation_only")
        self.assertIsNone(res["reused_solution_reference"])

    def test_7_full_lifecycle_and_corrective_action_feedback_promotion_rules(self):
        repo = HistoricalCaseRepository(db_path=self.db_path)

        # Case A: partially resolved -> must NOT become trusted reference
        case_a_id = repo.create_case({
            "case_code": "CASE-A",
            "batch_code": "PT-A1",
            "defect_type": "Bleeding",
            "ink_type": "Water-Based Ink",
            "fabric_type": "Cotton",
            "temperature_c": 165.0,
            "curing_time_sec": 90.0,
            "printing_pressure_bar": 3.6,
            "mesh_count": 110.0,
            "ambient_humidity_pct": 74.0,
            "print_speed_m_min": 12.0,
        })
        repo.investigate_and_recommend(case_a_id)
        repo.record_action_taken(case_a_id, "Lowered pressure to 2.9 bar")
        case_a = repo.record_outcome_feedback(
            case_a_id,
            outcome_status="partially_resolved",
            worked=False,
            engineer_name="Bhavadharani",
            safety_checks_completed=True,
            notes="Minor halo remained due to humidity",
        )
        self.assertFalse(case_a["is_trusted_reference"])

        # Case B: resolved + worked=True + safety_checks_completed=True -> becomes trusted
        case_b_id = repo.create_case({
            "case_code": "CASE-B",
            "batch_code": "PT-B1",
            "defect_type": "Bleeding",
            "ink_type": "Water-Based Ink",
            "fabric_type": "Cotton",
            "temperature_c": 165.0,
            "curing_time_sec": 90.0,
            "printing_pressure_bar": 3.6,
            "mesh_count": 110.0,
            "ambient_humidity_pct": 74.0,
            "print_speed_m_min": 12.0,
        })
        repo.investigate_and_recommend(case_b_id)
        repo.record_action_taken(case_b_id, "Lowered pressure to 2.4 bar and dehumidified bay to 55% RH")
        case_b = repo.record_outcome_feedback(
            case_b_id,
            outcome_status="resolved",
            worked=True,
            engineer_name="Bhavadharani",
            safety_checks_completed=True,
            notes="Clean edges verified under 10x loupe",
        )
        self.assertTrue(case_b["is_trusted_reference"])

        # Case C: new similar Bleeding batch reuses CASE-B (NOT CASE-A)
        case_c_id = repo.create_case({
            "case_code": "CASE-C",
            "batch_code": "PT-C1",
            "defect_type": "Bleeding",
            "ink_type": "Water-Based Ink",
            "fabric_type": "Cotton",
            "temperature_c": 165.0,
            "curing_time_sec": 90.0,
            "printing_pressure_bar": 3.5,
            "mesh_count": 110.0,
            "ambient_humidity_pct": 73.0,
            "print_speed_m_min": 12.0,
        })
        bundle = repo.investigate_and_recommend(case_c_id)
        self.assertEqual(bundle["reference_mode"], "trusted_historical_reuse")
        self.assertEqual(bundle["reused_solution_reference"]["source_case_code"], "CASE-B")

        analytics = repo.get_feedback_analytics()
        self.assertEqual(analytics["total_feedback_entries"], 2)
        self.assertEqual(analytics["successful_actions"], 1)
        self.assertEqual(analytics["unsuccessful_actions_count"], 1)
        self.assertEqual(analytics["unsuccessful_actions"][0]["outcome_status"], "partially_resolved")


if __name__ == "__main__":
    unittest.main(verbosity=2)
