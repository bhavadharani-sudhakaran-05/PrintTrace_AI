"""
Phase 7E — Reusable Non-ML Real Photograph Validation Harness for PrintTrace AI.

Evaluates user-supplied mobile dress photographs (close-ups or full-garment shots)
against the active Non-ML OpenCV detector and optional domain root-cause engine
WITHOUT writing to or modifying the production SQLite database.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

AI_ROOT = Path(__file__).resolve().parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from detector import detect_textile_defect
from root_cause import investigate_root_causes

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

FOLDER_LABEL_ALIASES = {
    "cracking": "Cracking",
    "bleeding": "Bleeding",
    "fading": "Fading",
    "pinholes": "Pinholes",
    "uneven_coverage": "Uneven Coverage",
    "uneven": "Uneven Coverage",
    "normal": "No Defect",
    "clean": "No Defect",
    "no_defect": "No Defect",
    "no defect": "No Defect",
    "uncertain": "Uncertain",
}


def _normalize_expected_label(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    key = raw.strip().lower()
    return FOLDER_LABEL_ALIASES.get(key, raw.strip())


def _load_manifest(manifest_path: Optional[Path]) -> Dict[str, Dict[str, str]]:
    if not manifest_path or not manifest_path.exists():
        return {}
    mapping: Dict[str, Dict[str, str]] = {}
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            fn = (row.get("filename") or row.get("image_filename") or "").strip()
            if fn:
                mapping[fn] = {k: (v or "").strip() for k, v in row.items()}
    return mapping


def _collect_image_paths(input_path: Path) -> List[Path]:
    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() in SUPPORTED_EXTS else []
    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")
    return sorted(
        p for p in input_path.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    )


def _draw_evidence_overlay(image_bytes: bytes, result: Dict[str, Any], out_path: Path) -> None:
    arr = np.frombuffer(image_bytes, np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        return
    h, w = bgr.shape[:2]
    vis = bgr.copy()

    bbox = result.get("bbox") or {}
    if float(bbox.get("w", 0.0)) > 0.0 and float(bbox.get("h", 0.0)) > 0.0:
        x0 = int(round(float(bbox["x"]) / 100.0 * w))
        y0 = int(round(float(bbox["y"]) / 100.0 * h))
        x1 = min(w - 1, x0 + int(round(float(bbox["w"]) / 100.0 * w)))
        y1 = min(h - 1, y0 + int(round(float(bbox["h"]) / 100.0 * h)))
        color = (0, 165, 255) if result.get("defectType") == "Uncertain" else (48, 48, 235)
        cv2.rectangle(vis, (x0, y0), (x1, y1), color, max(2, min(w, h) // 180))
        label = f"{result.get('defectType')} ({result.get('severity')}, {result.get('confidencePct')}%)"
        cv2.putText(vis, label, (max(4, x0), max(22, y0 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

    for sd in result.get("secondaryDefects", []) or []:
        sb = sd.get("bbox") or {}
        if float(sb.get("w", 0.0)) > 0.0:
            sx0 = int(round(float(sb["x"]) / 100.0 * w))
            sy0 = int(round(float(sb["y"]) / 100.0 * h))
            sx1 = min(w - 1, sx0 + int(round(float(sb["w"]) / 100.0 * w)))
            sy1 = min(h - 1, sy0 + int(round(float(sb["h"]) / 100.0 * h)))
            cv2.rectangle(vis, (sx0, sy0), (sx1, sy1), (0, 195, 255), max(1, min(w, h) // 240))
            s_lbl = f"2nd: {sd.get('defectType')} ({sd.get('score')})"
            cv2.putText(vis, s_lbl, (max(4, sx0), min(h - 8, sy1 + 16)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 195, 255), 1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), vis)


def validate_photo_collection(
    input_path: Path,
    output_dir: Optional[Path] = None,
    manifest_path: Optional[Path] = None,
    production_params: Optional[Dict[str, Any]] = None,
    save_overlays: bool = False,
    include_root_cause: bool = False,
) -> Dict[str, Any]:
    """
    Runs read-only Non-ML inspection across a photo file or directory.
    Never modifies the production SQLite database or detector thresholds.
    """
    params = dict(production_params or {"ink_type": "Reactive Ink", "fabric_type": "Cotton"})
    manifest = _load_manifest(manifest_path)
    image_paths = _collect_image_paths(input_path)

    records: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []
    pred_counts: Counter[str] = Counter()
    labelled_total = 0
    labelled_matches = 0
    confusion: Dict[str, Dict[str, int]] = {}

    overlays_dir = (output_dir / "overlays") if (output_dir and save_overlays) else None

    for idx, img_path in enumerate(image_paths, start=1):
        rel = img_path.name if input_path.is_file() else str(img_path.relative_to(input_path))
        meta_row = manifest.get(img_path.name) or manifest.get(rel) or {}
        parent_lbl = _normalize_expected_label(img_path.parent.name) if not input_path.is_file() else None
        expected = _normalize_expected_label(meta_row.get("expected_class") or meta_row.get("defect_class")) or (
            parent_lbl if parent_lbl in set(FOLDER_LABEL_ALIASES.values()) else None
        )

        try:
            with Image.open(img_path) as pil_im:
                fmt = (pil_im.format or "").upper()
                width, height = pil_im.size
                mode = pil_im.mode
            if width < 128 or height < 128:
                errors.append({"file": rel, "error": f"Resolution {width}x{height} below 128x128 minimum"})
                continue
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            errors.append({"file": rel, "error": f"Unreadable/corrupted image: {exc}"})
            continue

        raw_bytes = img_path.read_bytes()
        t0 = time.perf_counter()
        try:
            res = detect_textile_defect(raw_bytes, params)
        except ValueError as exc:
            errors.append({"file": rel, "error": str(exc)})
            continue
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        pred = str(res["defectType"])
        pred_counts[pred] += 1

        match: Optional[bool] = None
        if expected is not None:
            labelled_total += 1
            match = pred == expected
            if match:
                labelled_matches += 1
            confusion.setdefault(expected, {})
            confusion[expected][pred] = confusion[expected].get(pred, 0) + 1

        cv_m = res["cvMetrics"]
        rec: Dict[str, Any] = {
            "file": rel,
            "format": fmt,
            "resolution": f"{width}x{height}",
            "mode": mode,
            "latencyMs": elapsed_ms,
            "expectedClass": expected,
            "predictedClass": pred,
            "matchedExpected": match,
            "defectDetected": res["defectDetected"],
            "severity": res["severity"],
            "signalStrengthPct": res["confidencePct"],
            "signalMargin": cv_m.get("signalMargin"),
            "bbox": res["bbox"],
            "secondaryDefects": res.get("secondaryDefects", []),
            "scores": {
                "Cracking": cv_m["crackScore"],
                "Bleeding": cv_m["bleedScore"],
                "Fading": cv_m["fadeScore"],
                "Pinholes": cv_m["pinholeScore"],
                "Uneven Coverage": cv_m["unevenScore"],
            },
            "printedAreaPct": cv_m.get("printedAreaPct"),
            "defectAreaPct": cv_m.get("defectAreaPct"),
            "printSubstrateDeltaE": cv_m.get("printSubstrateDeltaE"),
            "uncertainReason": cv_m.get("uncertainReason"),
            "photoMetadata": meta_row,
        }

        if include_root_cause:
            rec["rootCausePreview"] = investigate_root_causes(pred, params)

        if overlays_dir is not None:
            safe_name = f"{idx:03d}_{img_path.stem}_overlay.png"
            _draw_evidence_overlay(raw_bytes, res, overlays_dir / safe_name)
            rec["overlayFile"] = safe_name

        records.append(rec)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_path": str(input_path),
        "total_files_discovered": len(image_paths),
        "evaluated_count": len(records),
        "rejected_or_error_count": len(errors),
        "errors": errors,
        "prediction_distribution": dict(sorted(pred_counts.items())),
        "labelled_evaluation": {
            "labelled_count": labelled_total,
            "exact_primary_matches": labelled_matches,
            "sample_match_rate_pct": round((labelled_matches / labelled_total) * 100.0, 1) if labelled_total > 0 else None,
            "confusion_matrix": confusion,
            "note": "Observed sample match rate only; do not generalize as field accuracy without balanced real mobile datasets.",
        },
        "production_params_used": params,
        "records": records,
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "validation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        (output_dir / "validation_summary.md").write_text(_render_markdown_summary(summary), encoding="utf-8")

    return summary


def _render_markdown_summary(summary: Dict[str, Any]) -> str:
    lines = [
        "# PrintTrace AI — Photo Validation Run Summary",
        "",
        f"- **Generated:** {summary['generated_at']}",
        f"- **Input:** `{summary['input_path']}`",
        f"- **Evaluated:** `{summary['evaluated_count']}` / `{summary['total_files_discovered']}` images (`{summary['rejected_or_error_count']}` rejected/errors)",
        f"- **Prediction Distribution:** `{summary['prediction_distribution']}`",
        "",
    ]
    lab = summary["labelled_evaluation"]
    if lab["labelled_count"] > 0:
        lines.extend([
            f"- **Labelled Images:** `{lab['labelled_count']}` | **Primary Matches:** `{lab['exact_primary_matches']}` (`{lab['sample_match_rate_pct']}%`)",
            f"  *(Note: {lab['note']})*",
            "",
        ])

    lines.extend([
        "| File | Resolution | Expected | Predicted | Severity | Signal% | Print ROI% | Defect% | Secondary Defects |",
        "|---|---|---|---|---|---:|---:|---:|---|",
    ])
    for r in summary["records"]:
        sec = ", ".join(f"{s['defectType']} ({s['score']})" for s in r.get("secondaryDefects", [])) or "—"
        exp = r["expectedClass"] or "Unlabelled"
        lines.append(
            f"| `{r['file']}` | {r['resolution']} | {exp} | **{r['predictedClass']}** | {r['severity']} | "
            f"{r['signalStrengthPct']} | {r['printedAreaPct']} | {r['defectAreaPct']} | {sec} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate real mobile dress photographs without modifying production DB.")
    parser.add_argument("--input", required=True, help="Path to an image file or directory of photographs")
    parser.add_argument("--manifest", default=None, help="Optional CSV manifest with filename,expected_class columns")
    parser.add_argument("--output-dir", default=None, help="Directory to write validation_summary.json/.md (and optional overlays)")
    parser.add_argument("--save-overlays", action="store_true", help="Save annotated bounding-box PNG overlays into output-dir/overlays")
    parser.add_argument("--include-root-cause", action="store_true", help="Include root_cause.py investigation preview per image")
    parser.add_argument("--ink-type", default="Reactive Ink")
    parser.add_argument("--fabric-type", default="Cotton")
    args = parser.parse_args()

    out_dir = Path(args.output_dir) if args.output_dir else (AI_ROOT / "validation_runs" / datetime.now().strftime("%Y%m%d_%H%M%S"))
    summary = validate_photo_collection(
        input_path=Path(args.input),
        output_dir=out_dir,
        manifest_path=Path(args.manifest) if args.manifest else None,
        production_params={"ink_type": args.ink_type, "fabric_type": args.fabric_type},
        save_overlays=args.save_overlays,
        include_root_cause=args.include_root_cause,
    )
    print(f"Evaluated {summary['evaluated_count']} images -> {out_dir}")
    print("Predictions:", summary["prediction_distribution"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
