"""
Phase 2 Dataset Audit & Duplicate / Data-Leakage Checker for PrintTrace AI.
Scans ai-service/datasets/textile_defects/ across the 6 target classes:
  cracking, bleeding, fading, pinholes, uneven_coverage, normal
Reports:
  - Image counts per class
  - Missing / insufficient classes
  - Supported image formats & resolutions
  - Exact duplicate files (SHA-256) across and within classes
  - Near-duplicate / augmented-leakage candidates (64-bit difference hash dHash)
"""

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from PIL import Image, UnidentifiedImageError

TARGET_CLASSES = [
    "cracking",
    "bleeding",
    "fading",
    "pinholes",
    "uneven_coverage",
    "normal",
]

VALID_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
MIN_RECOMMENDED_PER_CLASS = 100


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.tobytes())
    diff = 0
    bit = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            if pixels[row_start + col] > pixels[row_start + col + 1]:
                diff |= 1 << bit
            bit += 1
    return diff


def audit_dataset(dataset_root: Path) -> dict:
    class_counts = {}
    formats = defaultdict(int)
    resolutions = []
    corrupted = []
    sha_map = defaultdict(list)
    dhash_map = defaultdict(list)
    total_images = 0

    for cls in TARGET_CLASSES:
        cls_dir = dataset_root / cls
        if not cls_dir.exists():
            class_counts[cls] = 0
            continue

        files = [
            p for p in cls_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in VALID_EXTS
        ]
        class_counts[cls] = len(files)
        total_images += len(files)

        for p in files:
            rel = str(p.relative_to(dataset_root))
            sha = compute_sha256(p)
            sha_map[sha].append(rel)

            try:
                with Image.open(p) as im:
                    formats[im.format or p.suffix.lower()] += 1
                    resolutions.append(im.size)
                    dh = compute_dhash(im)
                    dhash_map[dh].append(rel)
            except (UnidentifiedImageError, OSError) as exc:
                corrupted.append({"file": rel, "error": str(exc)})

    exact_duplicates = [
        {"sha256": k, "files": v} for k, v in sha_map.items() if len(v) > 1
    ]
    near_duplicates = [
        {"dhash": hex(k), "files": v} for k, v in dhash_map.items() if len(v) > 1
    ]

    missing_classes = [cls for cls, cnt in class_counts.items() if cnt == 0]
    insufficient_classes = [
        cls for cls, cnt in class_counts.items() if 0 < cnt < MIN_RECOMMENDED_PER_CLASS
    ]

    res_summary = None
    if resolutions:
        widths = [r[0] for r in resolutions]
        heights = [r[1] for r in resolutions]
        res_summary = {
            "min_width": min(widths),
            "max_width": max(widths),
            "min_height": min(heights),
            "max_height": max(heights),
        }

    suitable_for_training = (
        len(missing_classes) == 0
        and len(insufficient_classes) == 0
        and len(corrupted) == 0
    )

    return {
        "dataset_root": str(dataset_root),
        "total_images": total_images,
        "images_per_class": class_counts,
        "missing_classes": missing_classes,
        "insufficient_classes_below_100": insufficient_classes,
        "formats": dict(formats),
        "resolution_summary": res_summary,
        "corrupted_files": corrupted,
        "exact_duplicate_groups": len(exact_duplicates),
        "exact_duplicate_files_extra": sum(len(g["files"]) - 1 for g in exact_duplicates),
        "near_duplicate_dhash_groups": len(near_duplicates),
        "suitable_for_training": suitable_for_training,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "datasets" / "textile_defects"
    report = audit_dataset(root)
    print(json.dumps(report, indent=2))
