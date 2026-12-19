"""
Phase 4 — FastAPI Endpoint Integration Tests using FastAPI TestClient.
Uses an isolated temporary SQLite database per test so backend/data/printtrace.db
is never read or modified.
"""

import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from main import app


def _make_png_bytes(size=(256, 256)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 45, 95)).save(buf, format="PNG")
    return buf.getvalue()


def _make_gif_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (30, 45, 95)).save(buf, format="GIF")
    return buf.getvalue()


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="pt_api_"))
        self.test_db = self.tmp_dir / "api_test.db"
        self.prev_db_path = app.state.db_path
        app.state.db_path = str(self.test_db)
        self.client = TestClient(app)

    def tearDown(self):
        app.state.db_path = self.prev_db_path
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_1_health_reports_non_ml_opencv_engine(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["cv_engine_ready"])
        self.assertFalse(data["ml_required"])
        self.assertEqual(data["analysis_mode"], "non_ml_opencv_numpy_v2")
        self.assertIn("non-ml", data["classification_status"].lower())

    def test_2_analyze_validates_images_and_runs_opencv_inspection(self):
        # Corrupted bytes -> 400
        bad_resp = self.client.post(
            "/analyze",
            files={"file": ("broken.png", b"not-an-image", "image/png")},
        )
        self.assertEqual(bad_resp.status_code, 400)

        # Unsupported GIF format -> 400
        gif_resp = self.client.post(
            "/analyze",
            files={"file": ("anim.gif", _make_gif_bytes(), "image/gif")},
        )
        self.assertEqual(gif_resp.status_code, 400)
        self.assertIn("Unsupported image format", gif_resp.json()["detail"])

        # Resolution below 128x128 -> 400
        small_resp = self.client.post(
            "/analyze",
            files={"file": ("small.png", _make_png_bytes((64, 64)), "image/png")},
        )
        self.assertEqual(small_resp.status_code, 400)

        # Invalid params -> 422
        bad_params_resp = self.client.post(
            "/analyze",
            files={"file": ("valid.png", _make_png_bytes(), "image/png")},
            data={"params": json.dumps({"ink_type": "Reactive Ink", "fabric_type": "Cotton", "temperature_c": 999})},
        )
        self.assertEqual(bad_params_resp.status_code, 422)

        # Valid image + valid params executes Non-ML OpenCV inspection -> 200
        analyze_resp = self.client.post(
            "/analyze",
            files={"file": ("valid.png", _make_png_bytes(), "image/png")},
            data={"params": json.dumps({"ink_type": "Reactive Ink", "fabric_type": "Cotton", "temperature_c": 160})},
        )
        self.assertEqual(analyze_resp.status_code, 200)
        body = analyze_resp.json()
        self.assertEqual(body["engine"], "python-fastapi-opencv")
        self.assertIn("defectType", body)
        self.assertIn("severity", body)
        self.assertIn("bbox", body)
        self.assertIn("crackScore", body["cvMetrics"])
        self.assertEqual(body["imageMetadata"]["format"], "PNG")

    def test_3_investigate_valid_normal_and_invalid_parameters(self):
        # Defective cracking scenario
        resp = self.client.post(
            "/investigate",
            json={
                "defect_type": "Cracking",
                "production_params": {
                    "ink_type": "Reactive Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 152,
                    "curing_time_sec": 55,
                    "printing_pressure_bar": 2.5,
                },
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        confirmed_ids = {c["rule_id"] for c in data["confirmed_causes"]}
        self.assertIn("CURING_TEMP_BELOW_MIN", confirmed_ids)
        self.assertIn("CURING_TIME_BELOW_MIN", confirmed_ids)
        self.assertGreaterEqual(len(data["possible_causes"]), 1)
        self.assertIsNotNone(data["historical_reuse"])

        # Normal production scenario
        norm_resp = self.client.post(
            "/investigate",
            json={
                "defect_type": "Normal",
                "production_params": {
                    "ink_type": "Reactive Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 170,
                    "curing_time_sec": 95,
                    "printing_pressure_bar": 2.5,
                },
                "include_historical_reuse": False,
            },
        )
        self.assertEqual(norm_resp.status_code, 200)
        self.assertEqual(norm_resp.json()["confirmed_causes"], [])
        self.assertEqual(norm_resp.json()["possible_causes"], [])

        # Invalid out-of-range temperature -> 422
        invalid_resp = self.client.post(
            "/investigate",
            json={
                "defect_type": "Cracking",
                "production_params": {
                    "ink_type": "Reactive Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 500,
                },
            },
        )
        self.assertEqual(invalid_resp.status_code, 422)

        # Uncertain visual state handled cleanly without fabricating causes
        unc_resp = self.client.post(
            "/investigate",
            json={
                "defect_type": "Uncertain",
                "production_params": {
                    "ink_type": "Reactive Ink",
                    "fabric_type": "Cotton",
                },
                "include_historical_reuse": False,
            },
        )
        self.assertEqual(unc_resp.status_code, 200)
        self.assertEqual(unc_resp.json()["defect_type"], "Uncertain")
        self.assertEqual(unc_resp.json()["confirmed_causes"], [])

        # Invalid defect category -> 422
        bad_defect = self.client.post(
            "/investigate",
            json={
                "defect_type": "FabricTornHole",
                "production_params": {
                    "ink_type": "Reactive Ink",
                    "fabric_type": "Cotton",
                },
            },
        )
        self.assertEqual(bad_defect.status_code, 422)

    def test_4_historical_match_endpoint(self):
        resp = self.client.post(
            "/historical/match",
            json={
                "defect_type": "Bleeding",
                "production_params": {
                    "ink_type": "Water-Based Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 165,
                    "curing_time_sec": 90,
                    "printing_pressure_bar": 3.6,
                    "ambient_humidity_pct": 74,
                },
                "historical_records": [
                    {
                        "case_code": "H-1",
                        "batch_code": "PT-701",
                        "defect_type": "Bleeding",
                        "defect_detected": True,
                        "ink_type": "Water-Based Ink",
                        "fabric_type": "Cotton",
                        "temperature_c": 165,
                        "curing_time_sec": 90,
                        "printing_pressure_bar": 3.6,
                        "mesh_count": 120,
                        "ambient_humidity_pct": 74,
                        "print_speed_m_min": 12,
                        "action_taken": "Lower pressure to 2.4 bar",
                        "outcome_status": "resolved",
                        "is_trusted_reference": True,
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["recurring_count"], 1)
        self.assertEqual(len(data["trusted_candidates"]), 1)
        self.assertIn("does not prove the same root cause", data["causation_disclaimer"].lower())

    def test_5_historical_cases_and_feedback_endpoints(self):
        # 1. Create untrusted partially_resolved case
        c1 = self.client.post(
            "/historical/cases",
            json={
                "case_code": "API-CASE-1",
                "defect_type": "Bleeding",
                "production_params": {
                    "batch_code": "PT-API-1",
                    "ink_type": "Water-Based Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 165,
                    "curing_time_sec": 90,
                    "printing_pressure_bar": 3.6,
                    "ambient_humidity_pct": 75,
                },
            },
        )
        self.assertEqual(c1.status_code, 201)
        c1_id = c1.json()["case"]["id"]

        # Feedback without action_taken must fail cleanly with 400
        no_action_fb = self.client.post(
            "/historical/feedback",
            json={
                "case_id": c1_id,
                "outcome_status": "resolved",
                "worked": True,
                "engineer_name": "Bhavadharani",
            },
        )
        self.assertEqual(no_action_fb.status_code, 400)

        # Partially resolved feedback -> stays untrusted
        fb1 = self.client.post(
            "/historical/feedback",
            json={
                "case_id": c1_id,
                "action_taken": "Lowered pressure to 3.0 bar",
                "outcome_status": "partially_resolved",
                "worked": False,
                "engineer_name": "Bhavadharani",
                "notes": "Halo reduced but not eliminated",
            },
        )
        self.assertEqual(fb1.status_code, 200)
        self.assertFalse(fb1.json()["case"]["is_trusted_reference"])

        # 2. Create second case and resolve with verification -> becomes trusted
        c2 = self.client.post(
            "/historical/cases",
            json={
                "case_code": "API-CASE-2",
                "defect_type": "Bleeding",
                "production_params": {
                    "batch_code": "PT-API-2",
                    "ink_type": "Water-Based Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 165,
                    "curing_time_sec": 90,
                    "printing_pressure_bar": 3.6,
                    "ambient_humidity_pct": 75,
                },
                "action_taken": "Lowered pressure to 2.4 bar and dehumidified print bay",
            },
        )
        self.assertEqual(c2.status_code, 201)
        c2_id = c2.json()["case"]["id"]

        fb2 = self.client.post(
            "/historical/feedback",
            json={
                "case_id": c2_id,
                "outcome_status": "resolved",
                "worked": True,
                "engineer_name": "Bhavadharani",
                "safety_checks_completed": True,
            },
        )
        self.assertEqual(fb2.status_code, 200)
        self.assertTrue(fb2.json()["case"]["is_trusted_reference"])

        # 3. Third similar case reuses API-CASE-2 (not API-CASE-1)
        c3 = self.client.post(
            "/historical/cases",
            json={
                "case_code": "API-CASE-3",
                "defect_type": "Bleeding",
                "production_params": {
                    "batch_code": "PT-API-3",
                    "ink_type": "Water-Based Ink",
                    "fabric_type": "Cotton",
                    "temperature_c": 165,
                    "curing_time_sec": 90,
                    "printing_pressure_bar": 3.5,
                    "ambient_humidity_pct": 74,
                },
            },
        )
        self.assertEqual(c3.status_code, 201)
        inv = c3.json()["investigation"]
        self.assertEqual(inv["reference_mode"], "trusted_historical_reuse")
        self.assertEqual(inv["reused_solution_reference"]["source_case_code"], "API-CASE-2")

        # 4. Non-existent case feedback -> 404
        missing_fb = self.client.post(
            "/historical/feedback",
            json={
                "case_id": 99999,
                "action_taken": "Test",
                "outcome_status": "resolved",
                "worked": True,
                "engineer_name": "Bhavadharani",
            },
        )
        self.assertEqual(missing_fb.status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
