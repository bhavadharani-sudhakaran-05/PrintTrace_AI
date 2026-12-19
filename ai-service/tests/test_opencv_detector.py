"""
Phase 7B — Unit Tests for Pure Non-ML OpenCV + NumPy Print Defect Inspector.
All test images are generated ephemerally in memory via NumPy/OpenCV (never saved to datasets/).
Covers:
  1. Illumination normalization & printed-region segmentation on uneven lighting.
  2. Clean prints (light-on-dark, dark-on-light, and multi-color prints -> No Defect).
  3. Dual-polarity Cracking detection & tight contour localization.
  4. Dye Bleeding halo detection & localization.
  5. Color Fading detection (low chroma + low contrast) vs. crisp white print guard.
  6. Micro-Pinhole blob detection vs. Cracking geometric separation.
  7. Uneven Coverage intra-ink dispersion detection.
  8. Severity tiers & evidence fields inside cvMetrics.
"""

import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from detector import detect_textile_defect


def _encode_png(bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise RuntimeError("Failed to encode test PNG")
    return buf.tobytes()


def _make_woven_base(w: int = 480, h: int = 360, bgr_color=(140, 60, 35)) -> np.ndarray:
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :] = bgr_color
    # Subtle woven textile yarn modulation
    yy, xx = np.mgrid[0:h, 0:w]
    weave = (((yy % 6) == 0).astype(np.float32) * 5.0 - ((xx % 6) == 0).astype(np.float32) * 5.0)
    img += weave[:, :, None]
    return np.clip(img, 0, 255).astype(np.uint8)


class TestNonMLOpenCVDetector(unittest.TestCase):
    def test_1_clean_prints_light_dark_and_multicolor_pass_no_defect(self):
        # Clean cream print on dark navy cloth with directional lighting tilt
        bg_dark = _make_woven_base(480, 360, (75, 42, 30))
        cv2.rectangle(bg_dark, (130, 85), (350, 275), (225, 235, 245), -1)
        # Apply smooth smartphone lighting gradient (+25 left to -25 right)
        xx = np.linspace(22.0, -22.0, 480, dtype=np.float32)[None, :, None]
        lit_dark = np.clip(bg_dark.astype(np.float32) + xx, 0, 255).astype(np.uint8)

        res1 = detect_textile_defect(_encode_png(lit_dark), {"ink_type": "Plastisol Ink", "fabric_type": "Cotton"})
        self.assertFalse(res1["defectDetected"])
        self.assertEqual(res1["defectType"], "No Defect")
        self.assertEqual(res1["severity"], "None")
        self.assertEqual(res1["bbox"], {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0})
        self.assertGreater(res1["cvMetrics"]["printedAreaPct"], 15.0)

        # Clean multi-color graphic on white cloth (must NOT false-trigger Uneven Coverage)
        bg_light = _make_woven_base(480, 360, (240, 240, 242))
        cv2.rectangle(bg_light, (90, 80), (235, 280), (45, 55, 210), -1)
        cv2.rectangle(bg_light, (245, 80), (390, 280), (200, 120, 35), -1)

        res2 = detect_textile_defect(_encode_png(bg_light), {"ink_type": "Reactive Ink", "fabric_type": "Cotton"})
        self.assertFalse(res2["defectDetected"], f"Clean multi-color print triggered {res2}")
        self.assertEqual(res2["defectType"], "No Defect")

    def test_2_cracking_detected_on_both_light_and_dark_inks_with_localized_bbox(self):
        # Light ink on dark cloth with jagged fissures in bottom-right area of print
        img = _make_woven_base(480, 360, (70, 40, 28))
        cv2.rectangle(img, (110, 70), (370, 290), (225, 232, 238), -1)
        for offset in range(-20, 45, 16):
            pts = np.array([
                [240, 175 + offset],
                [268, 188 + offset],
                [295, 170 + offset],
                [325, 192 + offset],
                [352, 178 + offset],
            ], dtype=np.int32)
            cv2.polylines(img, [pts], False, (70, 40, 28), thickness=3)

        res = detect_textile_defect(_encode_png(img), {"temperature_c": 155, "curing_time_sec": 60})
        self.assertTrue(res["defectDetected"])
        self.assertEqual(res["defectType"], "Cracking")
        self.assertIn(res["severity"], ("Low", "Medium", "High", "Critical"))
        self.assertGreater(res["bbox"]["x"], 35.0)
        self.assertGreater(res["bbox"]["w"], 5.0)
        self.assertGreater(res["cvMetrics"]["algorithmEvidence"]["crackComponents"], 0)

        # Dark ink on bright cloth with light-colored substrate fissures
        img_dark_ink = _make_woven_base(480, 360, (238, 240, 242))
        cv2.rectangle(img_dark_ink, (110, 70), (370, 290), (35, 35, 55), -1)
        for y_row in (120, 160, 200, 240):
            pts = np.array([[135, y_row], [190, y_row + 12], [250, y_row - 8], [335, y_row + 10]], dtype=np.int32)
            cv2.polylines(img_dark_ink, [pts], False, (235, 238, 240), thickness=3)

        res_dark = detect_textile_defect(_encode_png(img_dark_ink), {})
        self.assertTrue(res_dark["defectDetected"])
        self.assertEqual(res_dark["defectType"], "Cracking")

    def test_3_pinholes_detected_and_separated_from_cracking(self):
        img = _make_woven_base(480, 360, (70, 38, 25))
        cv2.rectangle(img, (100, 65), (380, 295), (228, 235, 240), -1)
        rng = np.random.default_rng(42)
        for _ in range(75):
            cx = int(rng.integers(125, 355))
            cy = int(rng.integers(90, 270))
            cv2.circle(img, (cx, cy), int(rng.integers(2, 4)), (65, 35, 22), -1)

        res = detect_textile_defect(_encode_png(img), {"mesh_count": 160})
        self.assertTrue(res["defectDetected"])
        self.assertEqual(res["defectType"], "Pinholes")
        self.assertGreater(res["cvMetrics"]["pinholeScore"], res["cvMetrics"]["crackScore"])
        self.assertGreaterEqual(res["cvMetrics"]["algorithmEvidence"]["pinholeCount"], 20)

    def test_4_bleeding_detected_via_chromatic_margin_halo(self):
        img = _make_woven_base(480, 360, (235, 235, 238)).astype(np.float32)
        # Soft blurred ink spread first, crisp ink core on top
        halo = np.zeros_like(img)
        cv2.circle(halo, (240, 180), 92, (40, 30, 215), -1)
        halo_blur = cv2.GaussianBlur(halo, (0, 0), sigmaX=12.0, sigmaY=12.0)
        mask_alpha = np.clip(np.max(halo_blur, axis=2, keepdims=True) / 215.0, 0.0, 0.72)
        img = img * (1.0 - mask_alpha) + np.array([[[40.0, 30.0, 215.0]]]) * mask_alpha
        out = np.clip(img, 0, 255).astype(np.uint8)
        cv2.circle(out, (240, 180), 58, (35, 20, 205), -1)

        res = detect_textile_defect(_encode_png(out), {"printing_pressure_bar": 3.6})
        self.assertTrue(res["defectDetected"])
        self.assertEqual(res["defectType"], "Bleeding")
        self.assertGreater(res["cvMetrics"]["algorithmEvidence"]["bleedHaloPct"], 10.0)

    def test_5_fading_detected_on_low_contrast_washed_out_print(self):
        img = _make_woven_base(480, 360, (132, 128, 125))
        cv2.circle(img, (240, 180), 95, (170, 166, 164), -1)
        cv2.rectangle(img, (80, 60), (140, 120), (166, 162, 160), -1)

        res = detect_textile_defect(_encode_png(img), {"temperature_c": 192, "curing_time_sec": 135})
        self.assertTrue(res["defectDetected"])
        self.assertEqual(res["defectType"], "Fading")
        self.assertLess(res["cvMetrics"]["printSubstrateDeltaE"], 45.0)

    def test_6_uneven_coverage_detected_on_mottled_print_density(self):
        img = _make_woven_base(480, 360, (75, 42, 30)).astype(np.float32)
        # Solid ink rectangle with pronounced uneven density sweep + mottled patches
        for x in range(95, 385):
            alpha = 0.25 + 0.72 * ((x - 95) / 290.0)
            band = 0.12 * np.sin((x - 95) * 0.08)
            a = float(np.clip(alpha + band, 0.15, 0.98))
            img[70:290, x] = img[70:290, x] * (1.0 - a) + np.array([225.0, 232.0, 240.0]) * a

        res = detect_textile_defect(_encode_png(np.clip(img, 0, 255).astype(np.uint8)), {"printing_pressure_bar": 1.6})
        self.assertTrue(res["defectDetected"])
        self.assertEqual(res["defectType"], "Uneven Coverage")
        self.assertGreater(res["cvMetrics"]["algorithmEvidence"]["intraInkDispersion"], 20.0)

    def test_7_invalid_bytes_raises_value_error(self):
        with self.assertRaises(ValueError):
            detect_textile_defect(b"invalid-image-bytes", {})

    def test_8_blank_unprinted_fabric_returns_uncertain_with_reliability_metadata(self):
        blank_cloth = _make_woven_base(480, 360, (125, 130, 135))
        res = detect_textile_defect(_encode_png(blank_cloth), {})
        self.assertFalse(res["defectDetected"])
        self.assertEqual(res["defectType"], "Uncertain")
        self.assertEqual(res["severity"], "Uncertain")
        cv = res["cvMetrics"]
        self.assertEqual(cv["scoreType"], "non_ml_algorithmic_evidence_score")
        self.assertEqual(cv["calibrationStatus"], "uncalibrated_heuristic_thresholds")
        self.assertFalse(cv["fallbackUsed"])
        self.assertIsNotNone(cv["uncertainReason"])
        self.assertEqual(res["secondaryDefects"], [])

    def test_9_cooccurring_bleeding_and_cracking_reports_secondary_defect(self):
        img = _make_woven_base(480, 360, (235, 235, 238)).astype(np.float32)
        # Dyed magenta/red ink halo (bleeding margin) around center block
        halo = np.zeros_like(img)
        cv2.rectangle(halo, (105, 65), (375, 295), (35, 20, 210), -1)
        halo_blur = cv2.GaussianBlur(halo, (0, 0), sigmaX=12.0, sigmaY=12.0)
        alpha = np.clip(np.max(halo_blur, axis=2, keepdims=True) / 210.0, 0.0, 0.72)
        img = img * (1.0 - alpha) + np.array([[[35.0, 20.0, 210.0]]]) * alpha
        out = np.clip(img, 0, 255).astype(np.uint8)
        cv2.rectangle(out, (125, 85), (355, 275), (40, 25, 205), -1)
        # Bright substrate fissures inside ink core
        for y_row in (120, 155, 190, 225):
            pts = np.array([[155, y_row], [205, y_row + 12], [260, y_row - 8], [320, y_row + 10]], dtype=np.int32)
            cv2.polylines(out, [pts], False, (235, 235, 238), thickness=3)

        res = detect_textile_defect(_encode_png(out), {"temperature_c": 152, "printing_pressure_bar": 3.7})
        self.assertTrue(res["defectDetected"])
        detected_set = {res["defectType"]} | {s["defectType"] for s in res["secondaryDefects"]}
        self.assertEqual(detected_set, {"Cracking", "Bleeding"})
        for sec in res["secondaryDefects"]:
            self.assertGreater(sec["bbox"]["w"], 0.0)
            self.assertGreaterEqual(sec["score"], 42.0)

    def test_10_out_of_focus_blur_suppresses_bleeding_and_flags_uncertain(self):
        img = _make_woven_base(480, 360, (235, 235, 238))
        cv2.circle(img, (240, 180), 65, (40, 30, 210), -1)
        blurred = cv2.GaussianBlur(img, (19, 19), sigmaX=5.0, sigmaY=5.0)

        res = detect_textile_defect(_encode_png(blurred), {})
        self.assertEqual(res["defectType"], "Uncertain")
        self.assertFalse(res["defectDetected"])
        self.assertLess(res["cvMetrics"]["algorithmEvidence"]["bleedFocusGate"], 0.6)

    def test_11_coarse_knit_substrate_background_does_not_trigger_false_pinholes(self):
        # Coarse textured cloth background + clean smooth solid print (no ink pinholes)
        img = np.full((360, 480, 3), (82, 52, 42), dtype=np.uint8)
        for y in range(10, 350, 14):
            for x in range(10, 470, 14):
                cv2.circle(img, (x, y), 2, (35, 20, 18), -1)
        cv2.rectangle(img, (120, 80), (360, 280), (225, 232, 238), -1)

        res = detect_textile_defect(_encode_png(img), {})
        self.assertFalse(res["defectDetected"], f"Coarse knit substrate leaked into print prediction: {res}")
        self.assertEqual(res["defectType"], "No Defect")
        self.assertGreater(res["cvMetrics"]["algorithmEvidence"]["bgWeaveSpotDensity"], 1.0)

    def test_12_split_asymmetric_background_returns_uncertain(self):
        # Left bright backdrop vs right dark backdrop simulating bad non-garment framing
        img = np.zeros((360, 480, 3), dtype=np.uint8)
        img[:, :240] = (235, 235, 235)
        img[:, 240:] = (35, 38, 52)
        cv2.circle(img, (240, 180), 65, (60, 75, 200), -1)

        res = detect_textile_defect(_encode_png(img), {})
        self.assertEqual(res["defectType"], "Uncertain")
        self.assertFalse(res["defectDetected"])
        self.assertGreaterEqual(res["cvMetrics"]["qualityAudit"]["borderQuadAsymmetry"], 45.0)


if __name__ == "__main__":
    unittest.main()
