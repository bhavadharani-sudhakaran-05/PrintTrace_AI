"""
Dataset Validation, Image Quality & Annotation Completeness Audit,
Duplicate / Near-Duplicate Detection, and Leakage-Safe Splitter
for PrintTrace AI (6-Class MobileNetV3 Pipeline).

Validates:
  - Supported image formats (.jpg, .jpeg, .png, .webp)
  - Six canonical defect classes (cracking, bleeding, fading, pinholes, uneven_coverage, normal)
  - Image readability via Pillow and OpenCV + minimum resolution >= 224x224 + blur/blank check
  - Annotation CSV schema, required metadata completeness, label consistency, and orphan rows
  - Exact SHA-256 duplicates and perceptual dHash near-duplicates (Hamming distance <= 4)
  - Batch-aware stratified Train/Val/Test split (70/15/15) preventing data leakage
"""

import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

VALID_CLASSES = (
    "cracking",
    "bleeding",
    "fading",
    "pinholes",
    "uneven_coverage",
    "normal",
)
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
REQUIRED_CSV_COLUMNS = [
    "image_filename",
    "defect_class",
    "fabric_type",
    "printing_method",
    "ink_type",
    "production_batch_id",
    "image_source",
    "annotation_status",
]
REQUIRED_METADATA_FIELDS = [
    "fabric_type",
    "printing_method",
    "ink_type",
    "production_batch_id",
    "image_source",
]
ALLOWED_ANNOTATION_STATUSES = {"verified", "pending_review", "rejected"}
MIN_IMAGE_DIM = 224
MIN_LAPLACIAN_VARIANCE = 10.0
NEAR_DUP_HAMMING_THRESHOLD = 4


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    arr = np.asarray(gray, dtype=np.uint8)
    diff = 0
    bit = 0
    for row in range(hash_size):
        for col in range(hash_size):
            if int(arr[row, col]) > int(arr[row, col + 1]):
                diff |= 1 << bit
            bit += 1
    return diff


def hamming_distance(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


def load_annotations_csv(csv_path: Path) -> Tuple[Dict[str, dict], List[str]]:
    errors: List[str] = []
    rows_by_filename: Dict[str, dict] = {}
    if not csv_path.exists():
        return rows_by_filename, errors

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or list(reader.fieldnames) != REQUIRED_CSV_COLUMNS:
            errors.append(
                f"annotations.csv header mismatch. Expected {REQUIRED_CSV_COLUMNS}, got {reader.fieldnames}"
            )
            return rows_by_filename, errors

        for idx, row in enumerate(reader, start=2):
            fname = (row.get("image_filename") or "").strip()
            cls = (row.get("defect_class") or "").strip().lower()
            status = (row.get("annotation_status") or "").strip().lower()

            if not fname:
                errors.append(f"CSV line {idx}: missing image_filename")
                continue
            if cls not in VALID_CLASSES:
                errors.append(f"CSV line {idx} ({fname}): invalid defect_class '{cls}'")
                continue
            if status not in ALLOWED_ANNOTATION_STATUSES:
                errors.append(f"CSV line {idx} ({fname}): invalid annotation_status '{status}'")
                continue

            missing_meta = [field for field in REQUIRED_METADATA_FIELDS if not (row.get(field) or "").strip()]

            rows_by_filename[fname] = {
                "image_filename": fname,
                "defect_class": cls,
                "fabric_type": (row.get("fabric_type") or "").strip(),
                "printing_method": (row.get("printing_method") or "").strip(),
                "ink_type": (row.get("ink_type") or "").strip(),
                "production_batch_id": (row.get("production_batch_id") or "").strip(),
                "image_source": (row.get("image_source") or "").strip(),
                "annotation_status": status,
                "missing_metadata_fields": missing_meta,
            }

    return rows_by_filename, errors


def validate_dataset(
    dataset_root: Path,
    annotations_csv: Optional[Path] = None,
    min_per_class: int = 20,
    require_complete_annotations: bool = False,
    sources_csv: Optional[Path] = None,
) -> dict:
    rejection_log: List[dict] = []
    valid_records: List[dict] = []

    if not dataset_root.exists():
        return {
            "valid": False,
            "errors": [f"Dataset root does not exist: {dataset_root}"],
            "total_valid_images": 0,
            "valid_records": [],
            "rejected_count": 0,
            "rejected": [],
            "class_counts": {c: 0 for c in VALID_CLASSES},
            "missing_classes": list(VALID_CLASSES),
            "insufficient_classes": [],
            "exact_duplicates": [],
            "near_duplicates": [],
            "annotation_completeness": {
                "annotations_file_present": False,
                "total_csv_rows": 0,
                "annotated_images": 0,
                "complete_metadata_images": 0,
                "unannotated_images": [],
                "incomplete_metadata_rows": [],
                "orphan_csv_rows": [],
                "completeness_pct": 0.0,
            },
        }

    unexpected_dirs = [
        d.name for d in dataset_root.iterdir() if d.is_dir() and d.name not in VALID_CLASSES
    ]
    for u in unexpected_dirs:
        rejection_log.append({"file": u, "reason": f"Invalid class folder '{u}'"})

    annotations_present = bool(annotations_csv and annotations_csv.exists())
    csv_annotations: Dict[str, dict] = {}
    csv_errors: List[str] = []
    if annotations_present and annotations_csv is not None:
        csv_annotations, csv_errors = load_annotations_csv(annotations_csv)

    approved_sources: Optional[set[str]] = None
    if sources_csv and sources_csv.exists():
        from scripts.source_registry import SourceRegistry

        approved_sources = {
            sid for sid, rec in SourceRegistry(sources_csv).list_sources().items()
            if rec["status"] == "approved"
        }

    seen_sha: Dict[str, str] = {}
    seen_dhashes: List[Tuple[int, str]] = []
    exact_duplicates: List[dict] = []
    near_duplicates: List[dict] = []

    matched_csv_keys: set[str] = set()
    unannotated_images: List[str] = []
    incomplete_metadata_rows: List[dict] = []
    annotated_image_count = 0
    complete_metadata_count = 0
    total_scanned_images = 0

    for cls in VALID_CLASSES:
        cls_dir = dataset_root / cls
        if not cls_dir.exists():
            continue

        for file_path in sorted(cls_dir.rglob("*")):
            if not file_path.is_file():
                continue

            rel_path = str(file_path.relative_to(dataset_root))
            ext = file_path.suffix.lower()
            if ext not in SUPPORTED_EXTENSIONS:
                rejection_log.append({
                    "file": rel_path,
                    "reason": f"Unsupported format '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
                })
                continue

            total_scanned_images += 1

            meta_key = None
            if file_path.name in csv_annotations:
                meta_key = file_path.name
            elif rel_path in csv_annotations:
                meta_key = rel_path
            meta = csv_annotations.get(meta_key) if meta_key else None

            if meta is not None and meta_key is not None:
                matched_csv_keys.add(meta_key)
                annotated_image_count += 1
                if meta["missing_metadata_fields"]:
                    incomplete_metadata_rows.append({
                        "file": rel_path,
                        "missing_fields": meta["missing_metadata_fields"],
                    })
                    if require_complete_annotations:
                        rejection_log.append({
                            "file": rel_path,
                            "reason": f"Incomplete annotation metadata: missing {meta['missing_metadata_fields']}",
                        })
                        continue
                else:
                    complete_metadata_count += 1

                if meta["annotation_status"] != "verified":
                    rejection_log.append({
                        "file": rel_path,
                        "reason": f"Annotation status is '{meta['annotation_status']}' (requires 'verified')",
                    })
                    continue
                if meta["defect_class"] != cls:
                    rejection_log.append({
                        "file": rel_path,
                        "reason": f"Label mismatch: folder='{cls}' vs CSV='{meta['defect_class']}'",
                    })
                    continue
                if approved_sources is not None and meta["image_source"] not in approved_sources:
                    rejection_log.append({
                        "file": rel_path,
                        "reason": f"Unapproved or unregistered image_source '{meta['image_source']}'",
                    })
                    continue
            else:
                unannotated_images.append(rel_path)
                if require_complete_annotations:
                    rejection_log.append({
                        "file": rel_path,
                        "reason": "Missing row in annotations.csv",
                    })
                    continue

            # Verify Pillow + OpenCV decoding, minimum dimensions, and visual non-blank variance
            try:
                with Image.open(file_path) as pil_img:
                    pil_img.verify()
                with Image.open(file_path) as pil_img:
                    width, height = pil_img.size
                    if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
                        rejection_log.append({
                            "file": rel_path,
                            "reason": f"Resolution {width}x{height} below minimum {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}",
                        })
                        continue
                    dhash = compute_dhash(pil_img)
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                rejection_log.append({"file": rel_path, "reason": f"Corrupted image (PIL): {exc}"})
                continue

            cv_img = cv2.imread(str(file_path), cv2.IMREAD_COLOR)
            if cv_img is None or cv_img.size == 0:
                rejection_log.append({"file": rel_path, "reason": "Corrupted or unreadable image (OpenCV)"})
                continue

            gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
            sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            if sharpness < MIN_LAPLACIAN_VARIANCE and float(np.std(gray)) < 3.0:
                rejection_log.append({
                    "file": rel_path,
                    "reason": "Blank or featureless image (near-zero pixel variance)",
                })
                continue

            sha = compute_sha256(file_path)
            if sha in seen_sha:
                exact_duplicates.append({"file": rel_path, "duplicate_of": seen_sha[sha]})
                rejection_log.append({
                    "file": rel_path,
                    "reason": f"Exact duplicate of {seen_sha[sha]}",
                })
                continue
            seen_sha[sha] = rel_path

            near_match = None
            for prev_hash, prev_file in seen_dhashes:
                if hamming_distance(dhash, prev_hash) <= NEAR_DUP_HAMMING_THRESHOLD:
                    near_match = prev_file
                    break
            if near_match is not None:
                near_duplicates.append({"file": rel_path, "near_duplicate_of": near_match})
                rejection_log.append({
                    "file": rel_path,
                    "reason": f"Near-duplicate of {near_match} (dHash distance <= {NEAR_DUP_HAMMING_THRESHOLD})",
                })
                continue
            seen_dhashes.append((dhash, rel_path))

            batch_id = (meta or {}).get("production_batch_id") or file_path.stem
            valid_records.append({
                "path": str(file_path),
                "rel_path": rel_path,
                "defect_class": cls,
                "production_batch_id": batch_id,
                "width": width,
                "height": height,
                "sha256": sha,
            })

    orphan_csv_rows = sorted(
        k for k in (set(csv_annotations.keys()) - matched_csv_keys)
        if csv_annotations[k]["annotation_status"] != "rejected"
    )
    rejected_csv_rows = sorted(
        k for k in (set(csv_annotations.keys()) - matched_csv_keys)
        if csv_annotations[k]["annotation_status"] == "rejected"
    )
    completeness_pct = (
        round((complete_metadata_count / total_scanned_images) * 100.0, 1)
        if total_scanned_images > 0
        else 0.0
    )

    class_counts = {c: 0 for c in VALID_CLASSES}
    for rec in valid_records:
        class_counts[rec["defect_class"]] += 1

    missing_classes = [c for c, cnt in class_counts.items() if cnt == 0]
    insufficient_classes = [c for c, cnt in class_counts.items() if 0 < cnt < min_per_class]

    errors = list(csv_errors)
    if require_complete_annotations and not annotations_present:
        errors.append("annotations.csv is missing (required for verified dataset completeness)")
    if unexpected_dirs:
        errors.append(f"Unexpected folders in dataset root: {unexpected_dirs}")
    if missing_classes:
        errors.append(f"Missing classes (0 valid images): {missing_classes}")
    if insufficient_classes:
        errors.append(
            f"Classes below minimum {min_per_class} images: "
            + ", ".join(f"{c} ({class_counts[c]})" for c in insufficient_classes)
        )
    if require_complete_annotations and orphan_csv_rows:
        errors.append(f"Orphan annotations.csv rows with missing image files: {len(orphan_csv_rows)}")

    return {
        "valid": len(errors) == 0 and len(valid_records) > 0,
        "errors": errors,
        "total_valid_images": len(valid_records),
        "class_counts": class_counts,
        "missing_classes": missing_classes,
        "insufficient_classes": insufficient_classes,
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
        "rejected_count": len(rejection_log),
        "rejected": rejection_log,
        "annotation_completeness": {
            "annotations_file_present": annotations_present,
            "total_csv_rows": len(csv_annotations),
            "total_scanned_images": total_scanned_images,
            "annotated_images": annotated_image_count,
            "complete_metadata_images": complete_metadata_count,
            "unannotated_images": unannotated_images,
            "incomplete_metadata_rows": incomplete_metadata_rows,
            "orphan_csv_rows": orphan_csv_rows,
            "rejected_csv_rows": rejected_csv_rows,
            "completeness_pct": completeness_pct,
        },
        "valid_records": valid_records,
    }


def create_leakage_safe_splits(
    valid_records: List[dict],
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> dict:
    """
    Splits deduplicated images into train / val / test grouped by (defect_class, production_batch_id)
    so photos from the same production batch never leak across splits.
    """
    rng = random.Random(seed)
    splits = {"train": [], "val": [], "test": []}

    for cls in VALID_CLASSES:
        cls_records = [r for r in valid_records if r["defect_class"] == cls]
        batch_groups: Dict[str, List[dict]] = defaultdict(list)
        for rec in cls_records:
            batch_groups[rec["production_batch_id"]].append(rec)

        grouped = list(batch_groups.values())
        rng.shuffle(grouped)

        total = len(cls_records)
        train_target = max(1, int(round(total * train_ratio)))
        val_target = max(1, int(round(total * val_ratio)))

        train_cnt = 0
        val_cnt = 0
        for grp in grouped:
            if train_cnt < train_target:
                splits["train"].extend(grp)
                train_cnt += len(grp)
            elif val_cnt < val_target:
                splits["val"].extend(grp)
                val_cnt += len(grp)
            else:
                splits["test"].extend(grp)

    output_dir.mkdir(parents=True, exist_ok=True)
    summary = {"train": 0, "val": 0, "test": 0, "per_class": {c: {"train": 0, "val": 0, "test": 0} for c in VALID_CLASSES}}

    for split_name, rows in splits.items():
        summary[split_name] = len(rows)
        manifest_path = output_dir / f"{split_name}_manifest.csv"
        with manifest_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["path", "rel_path", "defect_class", "production_batch_id", "sha256"]
            )
            writer.writeheader()
            for r in rows:
                summary["per_class"][r["defect_class"]][split_name] += 1
                writer.writerow({
                    "path": r["path"],
                    "rel_path": r["rel_path"],
                    "defect_class": r["defect_class"],
                    "production_batch_id": r["production_batch_id"],
                    "sha256": r["sha256"],
                })

    with (output_dir / "split_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1] / "datasets"
    dataset_dir = base / "textile_defects"
    annotations_file = base / "annotations.csv"
    splits_dir = base / "splits"

    report = validate_dataset(dataset_dir, annotations_file, min_per_class=20)
    printable = {k: v for k, v in report.items() if k != "valid_records"}

    if report["valid"]:
        split_summary = create_leakage_safe_splits(report["valid_records"], splits_dir)
        printable["split_summary"] = split_summary
    else:
        printable["split_summary"] = "SKIPPED: Dataset validation failed or classes are missing."

    print(json.dumps(printable, indent=2))
