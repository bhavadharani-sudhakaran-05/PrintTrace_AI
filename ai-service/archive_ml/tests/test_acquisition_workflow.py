"""
Phase 6A — Dataset Acquisition Workflow, Source Tracking, Authenticity Safeguards &
Manual Review Tool Unit Tests.
Uses isolated temporary directories so ai-service/datasets/ remains completely clean.
"""

import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.acquisition_intake import ingest_image, inspect_photo_authenticity
from scripts.review_annotations import AnnotationReviewer
from scripts.source_registry import SourceRegistry
from scripts.validate_and_split import VALID_CLASSES, create_leakage_safe_splits, validate_dataset


def _make_natural_weave_fixture(path: Path, seed_val: int, size=(256, 256)) -> None:
    """Creates a distinct textured pixel fixture (simulating macro surface grain for unit testing)."""
    rng = np.random.default_rng(seed_val)
    yy, xx = np.mgrid[0:size[1], 0:size[0]]
    weave = np.where(((xx + yy) % 6) < 3, 22, -18).astype(np.int16)

    base = np.zeros((size[1], size[0], 3), dtype=np.int16)
    base[:, :, 0] = 60 + weave + ((xx * (1 + (seed_val % 5))) % 90)
    base[:, :, 1] = 75 + weave + ((yy * (1 + ((seed_val * 3) % 5))) % 90)
    base[:, :, 2] = 100 + weave

    # Add distinct regional patches per seed_val so dHash values are genuinely distinct
    for k in range(5):
        x0 = int((seed_val * 37 + k * 53) % (size[0] - 50))
        y0 = int((seed_val * 43 + k * 61) % (size[1] - 50))
        color = [int((seed_val * 71 + k * 40) % 200), int((seed_val * 29 + k * 80) % 200), 180]
        base[y0:y0 + 44, x0:x0 + 44] = np.array(color, dtype=np.int16) + weave[y0:y0 + 44, x0:x0 + 44, None]

    noise = rng.integers(-12, 13, size=base.shape, dtype=np.int16)
    arr = np.clip(base + noise, 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGB").save(path, format="PNG")


class TestDatasetAcquisitionWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="pt_acq_"))
        self.raw_dir = self.tmp_dir / "raw"
        self.ds_dir = self.tmp_dir / "textile_defects"
        self.ann_csv = self.tmp_dir / "annotations.csv"
        self.src_csv = self.tmp_dir / "sources.csv"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        for cls in VALID_CLASSES:
            (self.ds_dir / cls).mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_1_source_registry_blocks_unapproved_sources(self):
        reg = SourceRegistry(self.src_csv)
        reg.register_source(
            source_id="SRC-PENDING",
            source_name="Unverified Camera",
            source_type="factory_camera",
            capture_location="Unit A",
            licence_or_permission="Internal Pending",
            camera_device="Nikon D5600",
            collector_name="Bhavadharani",
            collection_date="2026-12-18",
            status="pending_review",
        )
        raw_img = self.raw_dir / "photo1.png"
        _make_natural_weave_fixture(raw_img, 1)

        with self.assertRaises(ValueError) as ctx:
            ingest_image(
                source_image_path=raw_img,
                defect_class="cracking",
                fabric_type="Cotton",
                printing_method="Screen",
                ink_type="Reactive Ink",
                production_batch_id="BATCH-1",
                source_id="SRC-PENDING",
                dataset_root=self.ds_dir,
                annotations_csv=self.ann_csv,
                sources_csv=self.src_csv,
            )
        self.assertIn("approved", str(ctx.exception).lower())

    def test_2_authenticity_rejects_flat_synthetic_and_duplicates(self):
        reg = SourceRegistry(self.src_csv)
        reg.register_source(
            source_id="SRC-OK",
            source_name="Factory Booth",
            source_type="qc_inspection_booth",
            capture_location="Tiruppur Unit A",
            licence_or_permission="Internal Plant Ownership",
            camera_device="Sony Alpha",
            collector_name="Bhavadharani",
            collection_date="2026-12-18",
            status="approved",
        )

        # Flat synthetic solid/two-tone graphic must be rejected
        flat_img = self.raw_dir / "flat_synthetic.png"
        flat_arr = np.full((256, 256, 3), 210, dtype=np.uint8)
        flat_arr[50:200, 50:200] = [40, 40, 120]
        Image.fromarray(flat_arr).save(flat_img)
        check = inspect_photo_authenticity(flat_img)
        self.assertFalse(check["ok"])

        with self.assertRaises(ValueError):
            ingest_image(
                source_image_path=flat_img,
                defect_class="cracking",
                fabric_type="Cotton",
                printing_method="Screen",
                ink_type="Reactive Ink",
                production_batch_id="BATCH-1",
                source_id="SRC-OK",
                dataset_root=self.ds_dir,
                annotations_csv=self.ann_csv,
                sources_csv=self.src_csv,
            )

        # Natural textured image succeeds into pending_review
        real_img = self.raw_dir / "real1.png"
        _make_natural_weave_fixture(real_img, 42)
        res = ingest_image(
            source_image_path=real_img,
            defect_class="cracking",
            fabric_type="Cotton",
            printing_method="Screen",
            ink_type="Reactive Ink",
            production_batch_id="BATCH-1",
            source_id="SRC-OK",
            dataset_root=self.ds_dir,
            annotations_csv=self.ann_csv,
            sources_csv=self.src_csv,
        )
        self.assertTrue(res["ingested"])
        self.assertEqual(res["annotation"]["annotation_status"], "pending_review")
        # Original file preserved in raw/
        self.assertTrue(real_img.exists())

        # Exact duplicate even under a different filename or class must be rejected
        dup_img = self.raw_dir / "real1_copy.png"
        shutil.copy2(real_img, dup_img)
        with self.assertRaises(ValueError) as dup_ctx:
            ingest_image(
                source_image_path=dup_img,
                defect_class="bleeding",
                fabric_type="Cotton",
                printing_method="Screen",
                ink_type="Reactive Ink",
                production_batch_id="BATCH-2",
                source_id="SRC-OK",
                dataset_root=self.ds_dir,
                annotations_csv=self.ann_csv,
                sources_csv=self.src_csv,
            )
        self.assertIn("duplicate", str(dup_ctx.exception).lower())

    def test_3_manual_review_verify_relabel_reject_and_split_integration(self):
        reg = SourceRegistry(self.src_csv)
        reg.register_source(
            source_id="SRC-LAB",
            source_name="Lab Swatch Camera",
            source_type="controlled_lab_print",
            capture_location="Print Lab",
            licence_or_permission="Internal Lab Ownership",
            camera_device="Canon EOS",
            collector_name="Bhavadharani",
            collection_date="2026-12-18",
            status="approved",
        )

        # Ingest 1 image per class + 1 extra that gets relabeled + 1 that gets rejected
        for idx, cls in enumerate(VALID_CLASSES):
            for b in range(2):
                img_path = self.raw_dir / f"{cls}_{b}.png"
                _make_natural_weave_fixture(img_path, idx * 10 + b + 100)
                ingest_image(
                    source_image_path=img_path,
                    defect_class=cls,
                    fabric_type="Cotton",
                    printing_method="Screen",
                    ink_type="Reactive Ink",
                    production_batch_id=f"{cls}_BATCH_{b}",
                    source_id="SRC-LAB",
                    dataset_root=self.ds_dir,
                    annotations_csv=self.ann_csv,
                    sources_csv=self.src_csv,
                )

        # Ingest an image placed under 'bleeding' that a reviewer will relabel to 'fading'
        relabel_src = self.raw_dir / "mislabelled.png"
        _make_natural_weave_fixture(relabel_src, 901)
        ingest_image(
            source_image_path=relabel_src,
            defect_class="bleeding",
            fabric_type="Cotton",
            printing_method="Screen",
            ink_type="Discharge Ink",
            production_batch_id="fading_BATCH_EXTRA",
            source_id="SRC-LAB",
            dataset_root=self.ds_dir,
            annotations_csv=self.ann_csv,
            sources_csv=self.src_csv,
        )

        # Ingest one unsuitable image that reviewer rejects
        reject_src = self.raw_dir / "unsuitable.png"
        _make_natural_weave_fixture(reject_src, 902)
        ingest_image(
            source_image_path=reject_src,
            defect_class="pinholes",
            fabric_type="Cotton",
            printing_method="Screen",
            ink_type="Silicone Ink",
            production_batch_id="pinholes_BATCH_BAD",
            source_id="SRC-LAB",
            dataset_root=self.ds_dir,
            annotations_csv=self.ann_csv,
            sources_csv=self.src_csv,
        )

        reviewer = AnnotationReviewer(self.ds_dir, self.ann_csv, self.src_csv, self.tmp_dir / "rejected")
        pending = reviewer.list_pending()
        self.assertEqual(len(pending), 14)

        # Before verification, validate_dataset must yield 0 verified records
        pre_check = validate_dataset(
            self.ds_dir, self.ann_csv, min_per_class=2, require_complete_annotations=True, sources_csv=self.src_csv
        )
        self.assertFalse(pre_check["valid"])
        self.assertEqual(pre_check["total_valid_images"], 0)

        # Verify all 12 core images
        for cls in VALID_CLASSES:
            for b in range(2):
                reviewer.verify_annotation(f"{cls}_{b}.png", reviewer="Bhavadharani")

        # Relabel mislabelled.png from bleeding -> fading
        relab_res = reviewer.verify_annotation(
            "mislabelled.png", reviewer="Bhavadharani", corrected_class="fading", notes="Actually thermal fading"
        )
        self.assertEqual(relab_res["updated"]["defect_class"], "fading")
        self.assertTrue((self.ds_dir / "fading" / "mislabelled.png").exists())
        self.assertFalse((self.ds_dir / "bleeding" / "mislabelled.png").exists())

        # Reject unsuitable.png
        rej_res = reviewer.reject_annotation("unsuitable.png", reviewer="Bhavadharani", reason="Out of focus")
        self.assertEqual(rej_res["updated"]["annotation_status"], "rejected")
        self.assertFalse((self.ds_dir / "pinholes" / "unsuitable.png").exists())
        self.assertTrue((self.tmp_dir / "rejected" / "unsuitable.png").exists())

        self.assertEqual(len(reviewer.list_pending()), 0)

        # Now validate_dataset passes with 13 verified images and batch-grouped splits succeed
        post_check = validate_dataset(
            self.ds_dir, self.ann_csv, min_per_class=2, require_complete_annotations=True, sources_csv=self.src_csv
        )
        self.assertTrue(post_check["valid"], msg=post_check["errors"])
        self.assertEqual(post_check["total_valid_images"], 13)
        self.assertEqual(post_check["class_counts"]["fading"], 3)

        splits = create_leakage_safe_splits(post_check["valid_records"], self.tmp_dir / "splits")
        self.assertEqual(splits["train"] + splits["val"] + splits["test"], 13)


if __name__ == "__main__":
    unittest.main(verbosity=2)
