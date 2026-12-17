import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.validate_and_split import VALID_CLASSES, create_leakage_safe_splits, validate_dataset
from root_cause import investigate_root_causes
from history_matcher import match_historical_cases


class TestValidationDedupAndRules(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="pt_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _make_distinct_img(self, path: Path, seed_val: int, size=(256, 256)):
        img = Image.new("RGB", size, ((seed_val * 37) % 255, (seed_val * 73) % 255, (seed_val * 109) % 255))
        draw = ImageDraw.Draw(img)
        # Draw distinct geometric patterns per seed_val so dHashes are genuinely different
        for k in range(4):
            x0 = ((seed_val * 29 + k * 53) % (size[0] - 40))
            y0 = ((seed_val * 41 + k * 47) % (size[1] - 40))
            draw.rectangle([x0, y0, x0 + 35, y0 + 35], fill=((seed_val * 97 + k * 60) % 255, 220, 40))
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, format="PNG")

    def test_validation_rejects_bad_formats_corrupted_small_and_invalid_dir(self):
        ds = self.tmp_dir / "textile_defects"
        for c in VALID_CLASSES:
            (ds / c).mkdir(parents=True, exist_ok=True)

        # Valid image
        self._make_distinct_img(ds / "cracking" / "good1.png", 1)
        # Unsupported extension
        (ds / "cracking" / "notes.txt").write_text("bad", encoding="utf-8")
        # Corrupted png
        (ds / "bleeding" / "corrupt.png").write_bytes(b"not-a-valid-png")
        # Too small (<128x128)
        self._make_distinct_img(ds / "fading" / "tiny.png", 2, size=(64, 64))
        # Invalid folder name
        (ds / "unknown_defect").mkdir()

        report = validate_dataset(ds, min_per_class=1)
        self.assertFalse(report["valid"])
        self.assertEqual(report["class_counts"]["cracking"], 1)
        self.assertEqual(report["class_counts"]["bleeding"], 0)
        self.assertEqual(report["class_counts"]["fading"], 0)
        self.assertGreaterEqual(report["rejected_count"], 4)

    def test_exact_and_near_duplicate_detection_and_batch_split(self):
        ds = self.tmp_dir / "textile_defects"
        ann_csv = self.tmp_dir / "annotations.csv"
        rows = []
        idx = 1

        # Create 6 distinct images per class grouped into 3 batches (2 images per batch)
        for cls in VALID_CLASSES:
            for b in range(3):
                batch_id = f"{cls}_BATCH_{b}"
                for s in range(2):
                    fname = f"{cls}_{b}_{s}.png"
                    self._make_distinct_img(ds / cls / fname, idx)
                    rows.append({
                        "image_filename": fname,
                        "defect_class": cls,
                        "fabric_type": "Cotton",
                        "printing_method": "Screen",
                        "ink_type": "Reactive Ink",
                        "production_batch_id": batch_id,
                        "image_source": "unit_test",
                        "annotation_status": "verified",
                    })
                    idx += 1

        # Add 1 exact duplicate and 1 near-duplicate (slightly brightened copy of cracking_0_0.png)
        shutil.copy2(ds / "cracking" / "cracking_0_0.png", ds / "cracking" / "cracking_exact_dup.png")
        with Image.open(ds / "cracking" / "cracking_0_0.png") as im:
            im.resize((240, 240)).save(ds / "cracking" / "cracking_near_dup.png")

        with ann_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        report = validate_dataset(ds, ann_csv, min_per_class=6)
        self.assertTrue(report["valid"], msg=report["errors"])
        self.assertEqual(len(report["exact_duplicates"]), 1)
        self.assertEqual(len(report["near_duplicates"]), 1)
        self.assertEqual(report["total_valid_images"], 36)

        splits_dir = self.tmp_dir / "splits"
        summary = create_leakage_safe_splits(report["valid_records"], splits_dir)
        self.assertEqual(summary["train"] + summary["val"] + summary["test"], 36)

        # Ensure zero batch_id overlap across splits
        split_batches = {}
        for split in ("train", "val", "test"):
            with (splits_dir / f"{split}_manifest.csv").open("r", encoding="utf-8") as f:
                split_batches[split] = {r["production_batch_id"] for r in csv.DictReader(f)}

        self.assertEqual(split_batches["train"] & split_batches["val"], set())
        self.assertEqual(split_batches["train"] & split_batches["test"], set())
        self.assertEqual(split_batches["val"] & split_batches["test"], set())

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
