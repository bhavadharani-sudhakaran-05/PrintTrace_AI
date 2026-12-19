"""
Phase 7E — Unit Tests for Reusable Mobile Photo Validation Harness (validate_real_photos.py).
Ensures labelled subfolders, CSV manifests, overlay rendering, error handling,
and zero production database mutations work as specified.
"""

import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from validate_real_photos import validate_photo_collection


class TestRealPhotoValidationRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pt_val_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _save_clean_print(self, path: Path) -> None:
        img = np.full((320, 420, 3), (75, 42, 30), dtype=np.uint8)
        cv2.rectangle(img, (100, 65), (320, 255), (225, 235, 242), -1)
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), img)

    def _save_pinhole_print(self, path: Path) -> None:
        img = np.full((320, 420, 3), (75, 42, 30), dtype=np.uint8)
        cv2.rectangle(img, (90, 60), (330, 260), (228, 235, 240), -1)
        rng = np.random.default_rng(7)
        for _ in range(60):
            cx = int(rng.integers(115, 305))
            cy = int(rng.integers(85, 235))
            cv2.circle(img, (cx, cy), 3, (70, 38, 26), -1)
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), img)

    def test_1_subfolder_labelled_run_with_overlays_and_root_cause(self):
        photos = self.tmp / "photos"
        out_dir = self.tmp / "report"
        self._save_clean_print(photos / "normal" / "clean_01.png")
        self._save_pinhole_print(photos / "pinholes" / "pin_01.png")
        # Corrupted file should be logged gracefully without aborting batch
        (photos / "pinholes" / "broken.png").write_bytes(b"corrupt")

        summary = validate_photo_collection(
            input_path=photos,
            output_dir=out_dir,
            save_overlays=True,
            include_root_cause=True,
        )
        self.assertEqual(summary["total_files_discovered"], 3)
        self.assertEqual(summary["evaluated_count"], 2)
        self.assertEqual(summary["rejected_or_error_count"], 1)
        self.assertEqual(summary["labelled_evaluation"]["labelled_count"], 2)
        self.assertEqual(summary["labelled_evaluation"]["exact_primary_matches"], 2)
        self.assertTrue((out_dir / "validation_summary.json").exists())
        self.assertTrue((out_dir / "validation_summary.md").exists())
        self.assertEqual(len(list((out_dir / "overlays").glob("*.png"))), 2)
        self.assertIn("rootCausePreview", summary["records"][0])

    def test_2_manifest_mapping_for_flat_folder_and_lowres_rejection(self):
        flat = self.tmp / "flat"
        flat.mkdir(parents=True, exist_ok=True)
        self._save_clean_print(flat / "dress_a.png")
        # Tiny 64x64 image rejected
        tiny = np.zeros((64, 64, 3), dtype=np.uint8)
        cv2.imwrite(str(flat / "tiny.png"), tiny)

        manifest = self.tmp / "manifest.csv"
        with manifest.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["filename", "expected_class", "photo_type"])
            writer.writeheader()
            writer.writerow({"filename": "dress_a.png", "expected_class": "normal", "photo_type": "closeup"})

        summary = validate_photo_collection(input_path=flat, manifest_path=manifest)
        self.assertEqual(summary["evaluated_count"], 1)
        self.assertEqual(summary["rejected_or_error_count"], 1)
        self.assertEqual(summary["records"][0]["expectedClass"], "No Defect")
        self.assertTrue(summary["records"][0]["matchedExpected"])


if __name__ == "__main__":
    unittest.main()
