"""
Phase 3A — Rule-Based Root Cause Engine, Corrective Action KB & Historical Matcher
Production Scenario Unit Tests.

NOTE: Parameter values in these test cases are illustrative test fixtures used
to exercise rule evaluation, boundary handling, and telemetry validation against
the configurable baseline limits in knowledge_base.json — they are NOT universal
factory production recommendations.
"""

import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from history_matcher import match_historical_cases
from root_cause import investigate_root_causes


ILLUSTRATIVE_SCENARIOS: List[Dict[str, Any]] = [
    {
        "name": "S01_Cracking_UnderCured_Plastisol",
        "defect_type": "Cracking",
        "params": {
            "ink_type": "Plastisol Ink",
            "ink_viscosity": "High (820 cP)",
            "fabric_type": "Cotton",
            "temperature_c": 152,
            "curing_time_sec": 55,
            "printing_pressure_bar": 2.4,
            "mesh_count": 120,
            "ambient_humidity_pct": 55,
            "print_speed_m_min": 12,
        },
        "expected_confirmed": {"CURING_TIME_BELOW_MIN", "CURING_TEMP_BELOW_MIN"},
    },
    {
        "name": "S02_Cracking_InkFabric_Mismatch_And_CoarseMesh",
        "defect_type": "Cracking",
        "params": {
            "ink_type": "Reactive Ink",
            "ink_viscosity": "Medium (450 cP)",
            "fabric_type": "Polyester",
            "temperature_c": 170,
            "curing_time_sec": 95,
            "printing_pressure_bar": 2.5,
            "mesh_count": 90,
            "ambient_humidity_pct": 50,
            "print_speed_m_min": 11,
        },
        "expected_confirmed": {"INK_FABRIC_INCOMPATIBILITY", "COARSE_MESH_OVERDEPOSIT"},
    },
    {
        "name": "S03_Cracking_TelemetryOptimal_HypothesesOnly",
        "defect_type": "Cracking",
        "params": {
            "ink_type": "Reactive Ink",
            "ink_viscosity": "Medium (460 cP)",
            "fabric_type": "Cotton",
            "temperature_c": 170,
            "curing_time_sec": 95,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120,
            "ambient_humidity_pct": 52,
            "print_speed_m_min": 12,
        },
        "expected_confirmed": set(),
    },
    {
        "name": "S04_Bleeding_HighPressure_LowViscosity_HighHumidity",
        "defect_type": "Bleeding",
        "params": {
            "ink_type": "Water-Based Ink",
            "ink_viscosity": "Low (210 cP)",
            "fabric_type": "Polyester-Cotton Blend",
            "temperature_c": 165,
            "curing_time_sec": 95,
            "printing_pressure_bar": 3.8,
            "mesh_count": 120,
            "ambient_humidity_pct": 78,
            "print_speed_m_min": 11,
        },
        "expected_confirmed": {"PRESSURE_ABOVE_MAX", "INK_VISCOSITY_TOO_LOW", "HIGH_AMBIENT_HUMIDITY"},
    },
    {
        "name": "S05_Fading_ThermalScorch_And_OverDwell",
        "defect_type": "Fading",
        "params": {
            "ink_type": "Discharge Ink",
            "ink_viscosity": "Medium (410 cP)",
            "fabric_type": "Cotton",
            "temperature_c": 192,
            "curing_time_sec": 135,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120,
            "ambient_humidity_pct": 52,
            "print_speed_m_min": 10,
        },
        "expected_confirmed": {"THERMAL_PIGMENT_SCORCH", "EXCESSIVE_DWELL_TIME"},
    },
    {
        "name": "S06_Fading_LowPressure_PigmentStarvation",
        "defect_type": "Fading",
        "params": {
            "ink_type": "Pigment Ink",
            "ink_viscosity": "Medium (440 cP)",
            "fabric_type": "Cotton",
            "temperature_c": 168,
            "curing_time_sec": 95,
            "printing_pressure_bar": 1.6,
            "mesh_count": 140,
            "ambient_humidity_pct": 50,
            "print_speed_m_min": 12,
        },
        "expected_confirmed": {"LOW_PRESSURE_PIGMENT_STARVATION"},
    },
    {
        "name": "S07_Pinholes_FastStroke_And_LowShear",
        "defect_type": "Pinholes",
        "params": {
            "ink_type": "Silicone Ink",
            "ink_viscosity": "High (760 cP)",
            "fabric_type": "Polyester",
            "temperature_c": 162,
            "curing_time_sec": 95,
            "printing_pressure_bar": 1.7,
            "mesh_count": 160,
            "ambient_humidity_pct": 45,
            "print_speed_m_min": 16,
        },
        "expected_confirmed": {"STROKE_SPEED_AIR_ENTRAPMENT", "LOW_SHEAR_PRESSURE"},
    },
    {
        "name": "S08_UnevenCoverage_LowPressure_HighViscosity",
        "defect_type": "uneven_coverage",
        "params": {
            "ink_type": "Plastisol Ink",
            "ink_viscosity": "1100 cP",
            "fabric_type": "Cotton",
            "temperature_c": 168,
            "curing_time_sec": 95,
            "printing_pressure_bar": 1.5,
            "mesh_count": 156,
            "ambient_humidity_pct": 50,
            "print_speed_m_min": 12,
        },
        "expected_confirmed": {"PRESSURE_OUT_OF_WINDOW", "HIGH_VISCOSITY_MESH_STARVATION"},
    },
    {
        "name": "S09_Normal_Reactive_Cotton",
        "defect_type": "Normal",
        "params": {
            "ink_type": "Reactive Ink",
            "ink_viscosity": "Medium (450 cP)",
            "fabric_type": "Cotton",
            "temperature_c": 170,
            "curing_time_sec": 95,
            "printing_pressure_bar": 2.5,
            "mesh_count": 120,
            "ambient_humidity_pct": 52,
            "print_speed_m_min": 11.5,
        },
        "expected_confirmed": set(),
    },
    {
        "name": "S10_Normal_Silicone_Polyester",
        "defect_type": "No Defect",
        "params": {
            "ink_type": "Silicone Ink",
            "ink_viscosity": "High (750 cP)",
            "fabric_type": "Polyester",
            "temperature_c": 162,
            "curing_time_sec": 95,
            "printing_pressure_bar": 2.5,
            "mesh_count": 140,
            "ambient_humidity_pct": 48,
            "print_speed_m_min": 11.0,
        },
        "expected_confirmed": set(),
    },
]


class TestRootCauseScenarios(unittest.TestCase):
    def test_all_ten_illustrative_scenarios_across_six_classes(self):
        for sc in ILLUSTRATIVE_SCENARIOS:
            with self.subTest(scenario=sc["name"]):
                res = investigate_root_causes(sc["defect_type"], sc["params"])
                confirmed_ids = {c["rule_id"] for c in res["confirmed_causes"]}
                self.assertEqual(confirmed_ids, sc["expected_confirmed"])

                # Every confirmed cause must carry status='confirmed' and quantitative evidence
                for c in res["confirmed_causes"]:
                    self.assertEqual(c["status"], "confirmed")
                    self.assertTrue(len(c["evidence"]) > 10)

                if res["defect_type"] == "Normal":
                    self.assertEqual(res["confirmed_causes"], [])
                    self.assertEqual(res["possible_causes"], [])
                    self.assertGreaterEqual(len(res["corrective_actions"]), 1)
                else:
                    # Hypotheses must always be explicitly marked status='hypothesis'
                    self.assertGreaterEqual(len(res["possible_causes"]), 1)
                    for h in res["possible_causes"]:
                        self.assertEqual(h["status"], "hypothesis")
                    self.assertGreaterEqual(len(res["corrective_actions"]), 1)

    def test_scenario_11_missing_and_invalid_parameters_do_not_fabricate_causes(self):
        res = investigate_root_causes(
            "Cracking",
            {
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": "very_hot",
                "curing_time_sec": -15,
                "printing_pressure_bar": None,
                "mesh_count": float("nan"),
                "ambient_humidity_pct": 145,
                "print_speed_m_min": "",
                "ink_viscosity": "unknown_visc",
            },
        )
        # Missing/invalid telemetry must not generate false confirmed_causes
        self.assertEqual(res["confirmed_causes"], [])
        flagged = {item["parameter"]: item["status"] for item in res["invalid_or_missing_parameters"]}
        self.assertEqual(flagged["temperature_c"], "invalid_numeric")
        self.assertIn("out_of_physical_range", flagged["curing_time_sec"])
        self.assertEqual(flagged["printing_pressure_bar"], "missing")
        self.assertEqual(flagged["mesh_count"], "invalid_non_finite")
        self.assertIn("out_of_physical_range", flagged["ambient_humidity_pct"])
        self.assertEqual(flagged["print_speed_m_min"], "missing")
        self.assertEqual(flagged["ink_viscosity"], "unrecognized_value")
        # Hypotheses remain available as non-confirmed physical checks
        self.assertGreaterEqual(len(res["possible_causes"]), 1)

    def test_scenario_12_inclusive_boundaries(self):
        # At exact inclusive minimum/maximum boundaries -> zero violations
        at_bound = investigate_root_causes(
            "Cracking",
            {
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 165.0,
                "curing_time_sec": 85,
                "mesh_count": 110,
                "printing_pressure_bar": 2.1,
                "ambient_humidity_pct": 65,
                "print_speed_m_min": 13.5,
                "ink_viscosity": "350 cP",
            },
        )
        self.assertEqual(at_bound["confirmed_causes"], [])

        # Just 1 unit below boundary -> confirmed violation triggers
        just_below = investigate_root_causes(
            "Cracking",
            {
                "ink_type": "Reactive Ink",
                "fabric_type": "Cotton",
                "temperature_c": 164.9,
                "curing_time_sec": 84,
                "mesh_count": 109,
                "printing_pressure_bar": 2.1,
                "ambient_humidity_pct": 65,
                "print_speed_m_min": 13.5,
                "ink_viscosity": "350 cP",
            },
        )
        confirmed_ids = {c["rule_id"] for c in just_below["confirmed_causes"]}
        self.assertEqual(
            confirmed_ids,
            {"CURING_TEMP_BELOW_MIN", "CURING_TIME_BELOW_MIN", "COARSE_MESH_OVERDEPOSIT"},
        )

    def test_scenario_13_historical_matching_does_not_claim_causation(self):
        history = [
            {
                "batch_code": "FIXTURE-201",
                "defect_type": "Bleeding",
                "defect_detected": True,
                "ink_type": "Water-Based Ink",
                "fabric_type": "Cotton",
                "temperature_c": 165,
                "curing_time_sec": 90,
                "printing_pressure_bar": 3.6,
                "mesh_count": 110,
                "ambient_humidity_pct": 75,
                "primary_action": "Reduce pressure to 2.4 bar",
                "status": "Resolved",
            }
        ]
        res = match_historical_cases(
            {
                "defect_type": "Bleeding",
                "ink_type": "Water-Based Ink",
                "fabric_type": "Cotton",
                "temperature_c": 165,
                "curing_time_sec": 90,
                "printing_pressure_bar": 3.6,
                "mesh_count": 110,
                "ambient_humidity_pct": 75,
            },
            history,
        )
        self.assertEqual(res["recurring_count"], 1)
        self.assertIn("does not prove the same root cause", res["causation_disclaimer"].lower())
        self.assertNotIn("proves", res["recurring_alert"].lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
