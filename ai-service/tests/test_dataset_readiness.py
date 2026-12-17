"""
Phase 5 — Dataset Collection Workflow, Annotation Completeness & Readiness Report Tests.
Uses isolated temporary directories so ai-service/datasets/textile_defects/ remains untouched.
"""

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

from scripts.dataset_readiness import generate_readiness_report
from scripts.validate_and_split import REQUIRED_CSV_COLUMNS, VALID_CLASSES, validate_dataset


def _save_textured_img(path: Path, seed_val: int, size=(256, 256)) -> None:
    img = Image.new("RGB", size, ((seed_val * 41) % 255, (seed_val * 79) % 255, (seed_val * 113) % 255))
    draw = ImageDraw.Draw(img)
    for k in range(5):
        x0 = (seed_val * 31 + k * 47) % (size[0] - 40)
        y0 = (seed_val * 43 + k * 53) % (size[1] - 40)
        draw.rectangle([x0, y0, x0 + 34, y0 + 34], fill=((seed_val * 89 + k * 55) % 255, 230, 50))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")


class TestDatasetReadinessWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="pt_ready_"))

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_1_empty_dataset_not_ready_and_missing_annotations(self):
        ds = self.tmp_dir / "textile_defects"
        for cls in VALID_CLASSES:
            (ds / cls).mkdir(parents=True, exist_ok=True)
        ann = self.tmp_dir / "annotations.csv"
        out = self.tmp_dir / "out"

        rep = generate_readiness_report(ds, ann, output_dir=out, min_per_class=10)
        self.assertFalse(rep["ready_for_training"])
        self.assertEqual(rep["missing_classes"], list(VALID_CLASSES))
        self.assertFalse(rep["annotation_completeness"]["annotations_file_present"])
        self.assertTrue((out / "READINESS_REPORT.json").exists())
        self.assertTrue((out / "READINESS_REPORT.md").exists())

    def test_2_annotation_completeness_and_blank_or_lowres_rejection(self):
        ds = self.tmp_dir / "textile_defects"
        for cls in VALID_CLASSES:
            (ds / cls).mkdir(parents=True, exist_ok=True)
        ann = self.tmp_dir / "annotations.csv"

        # 1 valid annotated image, 1 unannotated image, 1 incomplete metadata image, 1 blank image, 1 low-res 200x200
        _save_textured_img(ds / "cracking" / "c_valid.png", 10)
        _save_textured_img(ds / "cracking" / "c_unannotated.png", 11)
        _save_textured_img(ds / "cracking" / "c_incomplete.png", 12)
        Image.new("RGB", (256, 256), (120, 120, 120)).save(ds / "bleeding" / "b_blank.png")
        _save_textured_img(ds / "fading" / "f_lowres.png", 13, size=(200, 200))

        rows = [
            {
                "image_filename": "c_valid.png",
                "defect_class": "cracking",
                "fabric_type": "Cotton",
                "printing_method": "Screen",
                "ink_type": "Reactive Ink",
                "production_batch_id": "B-001",
                "image_source": "factory_cam",
                "annotation_status": "verified",
            },
            {
                "image_filename": "c_incomplete.png",
                "defect_class": "cracking",
                "fabric_type": "",
                "printing_method": "Screen",
                "ink_type": "",
                "production_batch_id": "B-002",
                "image_source": "factory_cam",
                "annotation_status": "verified",
            },
            {
                "image_filename": "b_blank.png",
                "defect_class": "bleeding",
                "fabric_type": "Cotton",
                "printing_method": "Screen",
                "ink_type": "Water-Based Ink",
                "production_batch_id": "B-003",
                "image_source": "factory_cam",
                "annotation_status": "verified",
            },
            {
                "image_filename": "f_lowres.png",
                "defect_class": "fading",
                "fabric_type": "Cotton",
                "printing_method": "Screen",
                "ink_type": "Discharge Ink",
                "production_batch_id": "B-004",
                "image_source": "factory_cam",
                "annotation_status": "verified",
            },
            {
                "image_filename": "missing_on_disk.png",
                "defect_class": "normal",
                "fabric_type": "Cotton",
                "printing_method": "Screen",
                "ink_type": "Reactive Ink",
                "production_batch_id": "B-005",
                "image_source": "factory_cam",
                "annotation_status": "verified",
            },
        ]
        with ann.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REQUIRED_CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

        report = validate_dataset(ds, ann, min_per_class=1, require_complete_annotations=True)
        self.assertFalse(report["valid"])
        self.assertEqual(report["class_counts"]["cracking"], 1)
        self.assertEqual(report["class_counts"]["bleeding"], 0)
        self.assertEqual(report["class_counts"]["fading"], 0)

        comp = report["annotation_completeness"]
        self.assertTrue(comp["annotations_file_present"])
        self.assertEqual(len(comp["unannotated_images"]), 1)
        self.assertEqual(len(comp["incomplete_metadata_rows"]), 1)
        self.assertEqual(comp["orphan_csv_rows"], ["missing_on_disk.png"])

    def test_3_fully_verified_balanced_dataset_reports_ready(self):
        ds = self.tmp_dir / "textile_defects"
        ann = self.tmp_dir / "annotations.csv"
        rows = []
        idx = 1

        for cls in VALID_CLASSES:
            for b in range(4):
                fname = f"{cls}_{b}.png"
                _save_textured_img(ds / cls / fname, idx)
                rows.append({
                    "image_filename": fname,
                    "defect_class": cls,
                    "fabric_type": "Cotton",
                    "printing_method": "Screen",
                    "ink_type": "Reactive Ink",
                    "production_batch_id": f"{cls}_B{b}",
                    "image_source": "test_fixture",
                    "annotation_status": "verified",
                })
                idx += 1

        with ann.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REQUIRED_CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

        rep = generate_readiness_report(ds, ann, output_dir=self.tmp_dir, min_per_class=4)
        self.assertTrue(rep["ready_for_training"], msg=rep["blocking_reasons"])
        self.assertEqual(rep["total_valid_images"], 24)
        self.assertEqual(rep["missing_classes"], [])
        self.assertEqual(rep["annotation_completeness"]["completeness_pct"], 100.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
