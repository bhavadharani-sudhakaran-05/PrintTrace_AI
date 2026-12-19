"""
Phase 6A — Manual Annotation Review & Verification Tool for PrintTrace AI.

Supports human inspection of pending_review dataset entries:
  - List all pending_review records with source provenance & image metrics
  - Verify an annotation (status -> 'verified') after manual visual inspection
  - Relabel a misclassified image (updates annotations.csv AND moves file to corrected class folder)
  - Reject an unsuitable image (status -> 'rejected' and moves file out of active training folders)
"""

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.acquisition_intake import inspect_photo_authenticity
from scripts.source_registry import SourceRegistry
from scripts.validate_and_split import REQUIRED_CSV_COLUMNS, VALID_CLASSES


class AnnotationReviewer:
    def __init__(
        self,
        dataset_root: Path,
        annotations_csv: Path,
        sources_csv: Optional[Path] = None,
        rejected_dir: Optional[Path] = None,
    ):
        self.dataset_root = Path(dataset_root)
        self.annotations_csv = Path(annotations_csv)
        self.sources_csv = Path(sources_csv) if sources_csv else self.annotations_csv.parent / "sources.csv"
        self.rejected_dir = Path(rejected_dir) if rejected_dir else self.annotations_csv.parent / "rejected"
        self.review_log_path = self.annotations_csv.parent / "review_log.jsonl"

    def _load_rows(self) -> List[dict]:
        if not self.annotations_csv.exists():
            return []
        with self.annotations_csv.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or list(reader.fieldnames) != REQUIRED_CSV_COLUMNS:
                raise ValueError(f"annotations.csv header mismatch. Expected {REQUIRED_CSV_COLUMNS}")
            return [{k: (r.get(k) or "").strip() for k in REQUIRED_CSV_COLUMNS} for r in reader]

    def _save_rows(self, rows: List[dict]) -> None:
        with self.annotations_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REQUIRED_CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    def _find_image_on_disk(self, filename: str, expected_class: str) -> Optional[Path]:
        preferred = self.dataset_root / expected_class / filename
        if preferred.exists():
            return preferred
        for cls in VALID_CLASSES:
            candidate = self.dataset_root / cls / filename
            if candidate.exists():
                return candidate
        return None

    def _append_review_log(self, entry: dict) -> None:
        with self.review_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def list_pending(self) -> List[dict]:
        rows = self._load_rows()
        sources = SourceRegistry(self.sources_csv).list_sources() if self.sources_csv.exists() else {}
        pending: List[dict] = []

        for r in rows:
            if r["annotation_status"] != "pending_review":
                continue
            img_path = self._find_image_on_disk(r["image_filename"], r["defect_class"])
            photo_info = inspect_photo_authenticity(img_path) if img_path else {"ok": False, "reason": "Missing on disk"}
            src_info = sources.get(r["image_source"], {})
            pending.append({
                **r,
                "image_path": str(img_path) if img_path else None,
                "photo_check": {k: v for k, v in photo_info.items() if k not in {"dhash", "sha256"}},
                "source_details": src_info,
            })
        return pending

    def verify_annotation(
        self,
        image_filename: str,
        reviewer: str,
        corrected_class: Optional[str] = None,
        notes: str = "",
    ) -> dict:
        if not reviewer.strip():
            raise ValueError("reviewer name is required")

        rows = self._load_rows()
        target_row = next((r for r in rows if r["image_filename"] == image_filename), None)
        if target_row is None:
            raise ValueError(f"Image '{image_filename}' not found in annotations.csv")

        current_cls = target_row["defect_class"].lower()
        final_cls = corrected_class.strip().lower() if corrected_class else current_cls
        if final_cls not in VALID_CLASSES:
            raise ValueError(f"Invalid corrected_class '{final_cls}'. Allowed: {VALID_CLASSES}")

        img_path = self._find_image_on_disk(image_filename, current_cls)
        if img_path is None:
            raise ValueError(f"Image file '{image_filename}' missing from dataset folders")

        photo_check = inspect_photo_authenticity(img_path)
        if not photo_check["ok"]:
            raise ValueError(f"Cannot verify invalid image '{image_filename}': {photo_check['reason']}")

        # Move image file if relabeled to another class folder
        target_dir = self.dataset_root / final_cls
        target_dir.mkdir(parents=True, exist_ok=True)
        dest_path = target_dir / image_filename
        if img_path.resolve() != dest_path.resolve():
            if dest_path.exists():
                raise ValueError(f"Target path already exists: {dest_path}")
            shutil.move(str(img_path), str(dest_path))

        target_row["defect_class"] = final_cls
        target_row["annotation_status"] = "verified"
        self._save_rows(rows)

        log_entry: Dict[str, object] = {
            "action": "verified",
            "image_filename": image_filename,
            "previous_class": current_cls,
            "final_class": final_cls,
            "reviewer": reviewer.strip(),
            "notes": notes.strip(),
        }
        self._append_review_log(log_entry)
        return {"updated": target_row, "moved_to": str(dest_path), "log": log_entry}

    def reject_annotation(self, image_filename: str, reviewer: str, reason: str) -> dict:
        if not reviewer.strip() or not reason.strip():
            raise ValueError("reviewer and reason are required to reject an image")

        rows = self._load_rows()
        target_row = next((r for r in rows if r["image_filename"] == image_filename), None)
        if target_row is None:
            raise ValueError(f"Image '{image_filename}' not found in annotations.csv")

        img_path = self._find_image_on_disk(image_filename, target_row["defect_class"])
        moved_path = None
        if img_path is not None and img_path.exists():
            self.rejected_dir.mkdir(parents=True, exist_ok=True)
            dest = self.rejected_dir / image_filename
            shutil.move(str(img_path), str(dest))
            moved_path = str(dest)

        target_row["annotation_status"] = "rejected"
        self._save_rows(rows)

        log_entry = {
            "action": "rejected",
            "image_filename": image_filename,
            "reviewer": reviewer.strip(),
            "reason": reason.strip(),
            "moved_to": moved_path,
        }
        self._append_review_log(log_entry)
        return {"updated": target_row, "log": log_entry}


def parse_args():
    parser = argparse.ArgumentParser(description="Manual annotation review tool for PrintTrace AI")
    parser.add_argument("--list-pending", action="store_true", help="List pending_review images")
    parser.add_argument("--verify", type=str, default=None, help="Verify image_filename")
    parser.add_argument("--relabel", type=str, default=None, choices=VALID_CLASSES, help="Optional corrected class")
    parser.add_argument("--reject", type=str, default=None, help="Reject image_filename")
    parser.add_argument("--reviewer", type=str, default="", help="Reviewer name")
    parser.add_argument("--reason", type=str, default="", help="Rejection or review notes")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    datasets_dir = AI_ROOT / "datasets"
    reviewer_tool = AnnotationReviewer(
        dataset_root=datasets_dir / "textile_defects",
        annotations_csv=datasets_dir / "annotations.csv",
        sources_csv=datasets_dir / "sources.csv",
    )

    if args.list_pending:
        print(json.dumps(reviewer_tool.list_pending(), indent=2))
    elif args.verify:
        print(json.dumps(reviewer_tool.verify_annotation(args.verify, args.reviewer, args.relabel, args.reason), indent=2))
    elif args.reject:
        print(json.dumps(reviewer_tool.reject_annotation(args.reject, args.reviewer, args.reason), indent=2))
    else:
        print(json.dumps({"pending_count": len(reviewer_tool.list_pending())}, indent=2))
