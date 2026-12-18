"""
Phase 6A — Dataset Acquisition Intake & Authenticity Safeguards for PrintTrace AI.

Safely ingests genuine printed-textile photographs from staging into:
  ai-service/datasets/textile_defects/<defect_class>/
and logs complete metadata into:
  ai-service/datasets/annotations.csv (initially with annotation_status='pending_review').

Safeguards:
  1. Verifies source_id exists and is 'approved' in sources.csv.
  2. Never invents or guesses labels; all metadata fields are explicitly required.
  3. Validates image format, resolution >= 224x224, Pillow/OpenCV decoding,
     tonal richness, and woven/photographic micro-texture (rejects flat synthetic graphics/blank frames).
  4. Blocks exact SHA-256 duplicates and perceptual dHash near-duplicates across ALL six classes.
  5. Preserves original staged file in raw/ (copies rather than deletes source files).
"""

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.source_registry import SourceRegistry
from scripts.validate_and_split import (
    MIN_IMAGE_DIM,
    NEAR_DUP_HAMMING_THRESHOLD,
    REQUIRED_CSV_COLUMNS,
    SUPPORTED_EXTENSIONS,
    VALID_CLASSES,
    compute_dhash,
    compute_sha256,
    hamming_distance,
)


def inspect_photo_authenticity(image_path: Path) -> dict:
    """
    Checks that an image file is a genuine, readable color photograph with natural
    surface micro-texture (rejecting corrupted, blank, low-res, or flat synthetic graphics).
    """
    if not image_path.exists() or not image_path.is_file():
        return {"ok": False, "reason": f"File not found: {image_path}"}

    ext = image_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return {
            "ok": False,
            "reason": f"Unsupported format '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        }

    try:
        with Image.open(image_path) as pil_img:
            pil_img.verify()
        with Image.open(image_path) as pil_img:
            mode = pil_img.mode
            width, height = pil_img.size
            exif = pil_img.getexif()
            exif_tags = {
                "has_exif": bool(exif and len(exif) > 0),
                "camera_make": str(exif.get(271, "")).strip() if exif else "",
                "camera_model": str(exif.get(272, "")).strip() if exif else "",
            }
            dhash = compute_dhash(pil_img)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        return {"ok": False, "reason": f"Corrupted or unreadable image (PIL): {exc}"}

    if mode in {"1", "P"} and mode != "P":
        return {"ok": False, "reason": f"Unsupported binary/non-color mode '{mode}'"}
    if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
        return {
            "ok": False,
            "reason": f"Resolution {width}x{height} below minimum {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}",
        }

    bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        return {"ok": False, "reason": "OpenCV failed to decode image"}

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    unique_levels = int(len(np.unique(gray)))
    lum_std = float(np.std(gray))
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # Natural textile photos have surface weave micro-variation relative to a 3x3 median filter
    median = cv2.medianBlur(gray, 3)
    residual = np.abs(gray.astype(np.float32) - median.astype(np.float32))
    textured_ratio = float(np.mean(residual >= 1.0))

    if lum_std < 4.0 or unique_levels < 24:
        return {
            "ok": False,
            "reason": f"Low tonal richness (std={lum_std:.1f}, levels={unique_levels}); likely blank or flat fill",
        }

    if textured_ratio < 0.08 and lap_var < 80.0:
        return {
            "ok": False,
            "reason": (
                f"Flat/synthetic surface detected (textured_ratio={textured_ratio:.3f}, "
                f"lap_var={lap_var:.1f}); expected natural fabric weave photograph"
            ),
        }

    return {
        "ok": True,
        "width": width,
        "height": height,
        "mode": mode,
        "unique_levels": unique_levels,
        "lum_std": round(lum_std, 2),
        "laplacian_var": round(lap_var, 2),
        "textured_ratio": round(textured_ratio, 3),
        "dhash": dhash,
        "sha256": compute_sha256(image_path),
        **exif_tags,
    }


def _scan_existing_hashes(dataset_root: Path) -> Tuple[Dict[str, str], List[Tuple[int, str]]]:
    sha_map: Dict[str, str] = {}
    dhashes: List[Tuple[int, str]] = []
    for cls in VALID_CLASSES:
        cls_dir = dataset_root / cls
        if not cls_dir.exists():
            continue
        for fp in sorted(cls_dir.rglob("*")):
            if not fp.is_file() or fp.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            rel = str(fp.relative_to(dataset_root))
            sha_map[compute_sha256(fp)] = rel
            try:
                with Image.open(fp) as im:
                    dhashes.append((compute_dhash(im), rel))
            except (UnidentifiedImageError, OSError):
                continue
    return sha_map, dhashes


def _load_annotations_list(annotations_csv: Path) -> List[dict]:
    if not annotations_csv.exists():
        return []
    with annotations_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or list(reader.fieldnames) != REQUIRED_CSV_COLUMNS:
            raise ValueError(f"annotations.csv header mismatch. Expected {REQUIRED_CSV_COLUMNS}")
        return [{k: (r.get(k) or "").strip() for k in REQUIRED_CSV_COLUMNS} for r in reader]


def _write_annotations_list(annotations_csv: Path, rows: List[dict]) -> None:
    annotations_csv.parent.mkdir(parents=True, exist_ok=True)
    with annotations_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REQUIRED_CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def ingest_image(
    source_image_path: Path,
    defect_class: str,
    fabric_type: str,
    printing_method: str,
    ink_type: str,
    production_batch_id: str,
    source_id: str,
    dataset_root: Path,
    annotations_csv: Path,
    sources_csv: Path,
    target_filename: Optional[str] = None,
) -> dict:
    clean_class = defect_class.strip().lower()
    if clean_class not in VALID_CLASSES:
        raise ValueError(f"Invalid defect_class '{defect_class}'. Must be one of {VALID_CLASSES}")

    for field_name, val in [
        ("fabric_type", fabric_type),
        ("printing_method", printing_method),
        ("ink_type", ink_type),
        ("production_batch_id", production_batch_id),
        ("source_id", source_id),
    ]:
        if not val or not val.strip():
            raise ValueError(f"Missing required metadata field: {field_name}")

    registry = SourceRegistry(sources_csv)
    approved_src = registry.get_approved_source(source_id.strip())
    if not approved_src:
        raise ValueError(
            f"Source '{source_id}' is not registered with status='approved' in {sources_csv}."
        )

    photo_check = inspect_photo_authenticity(source_image_path)
    if not photo_check["ok"]:
        raise ValueError(f"Image rejected: {photo_check['reason']}")

    existing_sha, existing_dhashes = _scan_existing_hashes(dataset_root)
    sha = photo_check["sha256"]
    if sha in existing_sha:
        raise ValueError(f"Duplicate image rejected (exact SHA-256 match with {existing_sha[sha]})")

    dh = photo_check["dhash"]
    for prev_dh, prev_rel in existing_dhashes:
        if hamming_distance(dh, prev_dh) <= NEAR_DUP_HAMMING_THRESHOLD:
            raise ValueError(f"Near-duplicate image rejected (dHash <= {NEAR_DUP_HAMMING_THRESHOLD} of {prev_rel})")

    out_name = (target_filename or source_image_path.name).strip()
    dest_dir = dataset_root / clean_class
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / out_name
    if dest_path.exists():
        raise ValueError(f"Destination filename already exists: {dest_path}")

    existing_rows = _load_annotations_list(annotations_csv)
    if any(r["image_filename"] == out_name for r in existing_rows):
        raise ValueError(f"image_filename '{out_name}' already exists in annotations.csv")

    shutil.copy2(source_image_path, dest_path)

    new_row = {
        "image_filename": out_name,
        "defect_class": clean_class,
        "fabric_type": fabric_type.strip(),
        "printing_method": printing_method.strip(),
        "ink_type": ink_type.strip(),
        "production_batch_id": production_batch_id.strip(),
        "image_source": source_id.strip(),
        "annotation_status": "pending_review",
    }
    existing_rows.append(new_row)
    _write_annotations_list(annotations_csv, existing_rows)

    return {
        "ingested": True,
        "destination": str(dest_path),
        "annotation": new_row,
        "photo_metrics": {
            "width": photo_check["width"],
            "height": photo_check["height"],
            "textured_ratio": photo_check["textured_ratio"],
            "laplacian_var": photo_check["laplacian_var"],
            "has_exif": photo_check["has_exif"],
            "exif_warning": None if photo_check["has_exif"] else "No EXIF camera tags found; verify camera origin manually during review.",
        },
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Ingest a genuine printed-textile image into PrintTrace AI dataset")
    parser.add_argument("--image", required=True, help="Path to staged raw image")
    parser.add_argument("--defect-class", required=True, choices=VALID_CLASSES)
    parser.add_argument("--fabric-type", required=True)
    parser.add_argument("--printing-method", required=True)
    parser.add_argument("--ink-type", required=True)
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--target-name", default=None)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    datasets_dir = AI_ROOT / "datasets"
    result = ingest_image(
        source_image_path=Path(args.image),
        defect_class=args.defect_class,
        fabric_type=args.fabric_type,
        printing_method=args.printing_method,
        ink_type=args.ink_type,
        production_batch_id=args.batch_id,
        source_id=args.source_id,
        dataset_root=datasets_dir / "textile_defects",
        annotations_csv=datasets_dir / "annotations.csv",
        sources_csv=datasets_dir / "sources.csv",
        target_filename=args.target_name,
    )
    print(json.dumps(result, indent=2))
