import sys
import unittest
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from history_matcher import match_historical_cases
from root_cause import investigate_root_causes


class TestRulesAndHistoricalMatcher(unittest.TestCase):
    def test_root_cause_confirmed_vs_possible_causes(self):
        res = investigate_root_causes(
            "Cracking",
            {
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 152,
                "curing_time_sec": 55,
                "printing_pressure_bar": 2.5,
            },
        )
        confirmed_ids = {c["rule_id"] for c in res["confirmed_causes"]}
        self.assertIn("CURING_TIME_BELOW_MIN", confirmed_ids)
        self.assertIn("CURING_TEMP_BELOW_MIN", confirmed_ids)
        self.assertGreaterEqual(len(res["possible_causes"]), 1)
        self.assertGreaterEqual(len(res["corrective_actions"]), 2)
        self.assertGreaterEqual(len(res["verification_tests"]), 1)

    def test_historical_case_matcher(self):
        history = [
            {
                "batch_code": "PT-101",
                "defect_type": "Cracking",
                "defect_detected": True,
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 158,
                "curing_time_sec": 60,
                "printing_pressure_bar": 2.5,
                "mesh_count": 120,
                "ambient_humidity_pct": 55,
                "primary_action": "Increase curing time to 95s",
                "status": "Resolved",
            },
            {
                "batch_code": "PT-102",
                "defect_type": "Cracking",
                "defect_detected": True,
                "ink_type": "Plastisol Ink",
                "fabric_type": "Polyester",
                "temperature_c": 150,
                "curing_time_sec": 50,
                "printing_pressure_bar": 2.0,
                "mesh_count": 110,
                "ambient_humidity_pct": 60,
                "primary_action": "Raise oven temp to 168C",
                "status": "Resolved",
            },
        ]
        match_res = match_historical_cases(
            {
                "defect_type": "Cracking",
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 160,
                "curing_time_sec": 60,
                "printing_pressure_bar": 2.5,
                "mesh_count": 120,
                "ambient_humidity_pct": 55,
            },
            history,
        )
        self.assertEqual(match_res["recurring_count"], 2)
        self.assertEqual(match_res["similar_batches"][0]["batch_code"], "PT-101")


if __name__ == "__main__":
    unittest.main(verbosity=2)
