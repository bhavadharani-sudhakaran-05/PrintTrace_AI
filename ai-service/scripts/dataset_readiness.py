"""
Phase 5 — Dataset Readiness Report Generator for PrintTrace AI.

Produces READINESS_REPORT.json and READINESS_REPORT.md inside ai-service/datasets/
covering:
  1. Image count per class
  2. Missing classes
  3. Invalid images (corrupted, unsupported format, low resolution, blank)
  4. Duplicate & near-duplicate images
  5. Annotation completeness (annotations.csv schema, metadata fields, orphan rows)
  6. Overall training readiness verdict
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.validate_and_split import VALID_CLASSES, validate_dataset


def generate_readiness_report(
    dataset_root: Path,
    annotations_csv: Path,
    output_dir: Optional[Path] = None,
    min_per_class: int = 100,
) -> dict:
    validation = validate_dataset(
        dataset_root=dataset_root,
        annotations_csv=annotations_csv,
        min_per_class=min_per_class,
        require_complete_annotations=True,
    )

    ann = validation["annotation_completeness"]
    ready_for_training = bool(validation["valid"])

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_root": str(dataset_root),
        "annotations_csv": str(annotations_csv),
        "min_images_per_class_required": min_per_class,
        "ready_for_training": ready_for_training,
        "blocking_reasons": validation["errors"],
        "image_count_per_class": validation["class_counts"],
        "total_valid_images": validation["total_valid_images"],
        "missing_classes": validation["missing_classes"],
        "insufficient_classes": validation["insufficient_classes"],
        "invalid_images_count": validation["rejected_count"],
        "invalid_images": validation["rejected"],
        "duplicate_images": {
            "exact_duplicates_count": len(validation["exact_duplicates"]),
            "exact_duplicates": validation["exact_duplicates"],
            "near_duplicates_count": len(validation["near_duplicates"]),
            "near_duplicates": validation["near_duplicates"],
        },
        "annotation_completeness": ann,
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "READINESS_REPORT.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        (output_dir / "READINESS_REPORT.md").write_text(
            render_markdown_report(report), encoding="utf-8"
        )

    return report


def render_markdown_report(report: dict) -> str:
    verdict = "READY FOR TRAINING" if report["ready_for_training"] else "NOT READY FOR TRAINING"
    ann = report["annotation_completeness"]
    dups = report["duplicate_images"]

    lines = [
        "# PrintTrace AI — Dataset Readiness Report",
        "",
        f"- **Generated At (UTC):** `{report['generated_at']}`",
        f"- **Dataset Root:** `{report['dataset_root']}`",
        f"- **Minimum Images Per Class Required:** `{report['min_images_per_class_required']}`",
        f"- **Training Readiness Verdict:** **{verdict}**",
        "",
        "## 1. Image Count Per Class",
        "",
        "| Class | Valid Images | Status |",
        "|---|---:|---|",
    ]
    for cls in VALID_CLASSES:
        cnt = report["image_count_per_class"].get(cls, 0)
        if cnt == 0:
            status = "MISSING"
        elif cnt < report["min_images_per_class_required"]:
            status = f"INSUFFICIENT (< {report['min_images_per_class_required']})"
        else:
            status = "READY"
        lines.append(f"| `{cls}` | {cnt} | {status} |")

    lines.extend([
        "",
        f"- **Total Valid Images:** `{report['total_valid_images']}`",
        f"- **Missing Classes:** `{report['missing_classes']}`",
        "",
        "## 2. Invalid & Rejected Images",
        "",
        f"- **Rejected / Invalid Count:** `{report['invalid_images_count']}`",
    ])
    for item in report["invalid_images"][:20]:
        lines.append(f"  - `{item['file']}`: {item['reason']}")

    lines.extend([
        "",
        "## 3. Duplicate & Near-Duplicate Images",
        "",
        f"- **Exact Duplicates (SHA-256):** `{dups['exact_duplicates_count']}`",
        f"- **Near-Duplicates (dHash <= 4):** `{dups['near_duplicates_count']}`",
        "",
        "## 4. Annotation Completeness",
        "",
        f"- **annotations.csv Present:** `{ann['annotations_file_present']}`",
        f"- **Total CSV Rows:** `{ann['total_csv_rows']}`",
        f"- **Total Scanned Images:** `{ann['total_scanned_images']}`",
        f"- **Complete Verified Metadata Images:** `{ann['complete_metadata_images']}` (`{ann['completeness_pct']}%`)",
        f"- **Unannotated Images Count:** `{len(ann['unannotated_images'])}`",
        f"- **Incomplete Metadata Rows:** `{len(ann['incomplete_metadata_rows'])}`",
        f"- **Orphan CSV Rows:** `{len(ann['orphan_csv_rows'])}`",
        "",
        "## 5. Blocking Reasons",
        "",
    ])
    if report["blocking_reasons"]:
        for reason in report["blocking_reasons"]:
            lines.append(f"- {reason}")
    else:
        lines.append("- None. Dataset passes all quality, duplicate, annotation, and class-balance checks.")

    return "\n".join(lines) + "\n"


def parse_args():
    parser = argparse.ArgumentParser(description="Generate PrintTrace AI dataset readiness report")
    parser.add_argument("--min-per-class", type=int, default=100)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    datasets_dir = AI_ROOT / "datasets"
    rep = generate_readiness_report(
        dataset_root=datasets_dir / "textile_defects",
        annotations_csv=datasets_dir / "annotations.csv",
        output_dir=datasets_dir,
        min_per_class=args.min_per_class,
    )
    print(json.dumps(rep, indent=2))
