"""
Module 2: Non-ML Print Defect Inspection Engine (OpenCV + NumPy)

Phase 7F Target Improvements (Thresholds Unchanged):
  1. Adaptive 768px working scale to preserve hairline cracks and sub-millimeter pinholes.
  2. Border homogeneity check + image focus/exposure audit so non-garment backgrounds,
     heavy vignettes, or severe out-of-focus blur trigger `Uncertain` instead of
     confident false positives.
  3. Background-texture (weave pore) baseline subtraction in `_inspect_cracking_and_pinholes`
     plus reduced morphological over-bridging (`RETR_CCOMP` without double close) to
     avoid confusing fine decorative linework or coarse weave with defects.
  4. Hue-aligned, focus-gated capillary halo measurement in `_inspect_bleeding`.
  5. Raw-LAB chroma, print-to-substrate DeltaE, and tonal contrast analysis for fading.
  6. Dominant ink-bin spatial dispersion on deep interior print cores for uneven coverage.
  7. Contour-based defect localization (tight % bounding boxes) & co-occurring secondary defects.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

DEFECT_SEVERITY_THRESHOLDS = {
    "uncertain_low": 26.0,
    "detect": 32.0,
    "uncertain_high": 36.0,
    "medium": 50.0,
    "high": 70.0,
    "critical": 85.0,
}

SECONDARY_DEFECT_MIN_SCORE = 42.0


def _score_to_severity(score: float) -> str:
    if score >= DEFECT_SEVERITY_THRESHOLDS["critical"]:
        return "Critical"
    if score >= DEFECT_SEVERITY_THRESHOLDS["high"]:
        return "High"
    if score >= DEFECT_SEVERITY_THRESHOLDS["medium"]:
        return "Medium"
    if score >= DEFECT_SEVERITY_THRESHOLDS["detect"]:
        return "Low"
    return "None"


def _saturate(x: float, half_sat: float, cap: float = 97.0) -> float:
    if x <= 0.0:
        return 0.0
    return float(cap * (x / (x + half_sat)))


def _to_pct_bbox(x: int, y: int, bw: int, bh: int, img_w: int, img_h: int) -> Dict[str, float]:
    px = max(0.0, min(99.0, (x / max(1, img_w)) * 100.0))
    py = max(0.0, min(99.0, (y / max(1, img_h)) * 100.0))
    pw = max(2.0, min(100.0 - px, (bw / max(1, img_w)) * 100.0))
    ph = max(2.0, min(100.0 - py, (bh / max(1, img_h)) * 100.0))
    return {
        "x": round(px, 1),
        "y": round(py, 1),
        "w": round(pw, 1),
        "h": round(ph, 1),
    }


def _fit_border_illumination(l_raw: np.ndarray, border_mask: np.ndarray) -> np.ndarray:
    """
    Fits a smooth linear 2D illumination plane L_plane(x, y) = c0 + c1*x + c2*y over
    smooth unprinted border pixels, correcting directional smartphone lighting gradients
    without blurring across printed motif edges.
    """
    h, w = l_raw.shape
    ys, xs = np.where(border_mask)
    if xs.size < 20:
        return l_raw.copy()

    step = max(1, xs.size // 2000)
    xs_s = xs[::step].astype(np.float32) / float(max(1, w - 1)) - 0.5
    ys_s = ys[::step].astype(np.float32) / float(max(1, h - 1)) - 0.5
    vals = l_raw[ys[::step], xs[::step]].astype(np.float32)

    design = np.column_stack([np.ones_like(xs_s), xs_s, ys_s])
    coeffs, _, _, _ = np.linalg.lstsq(design, vals, rcond=None)
    grid_y, grid_x = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = grid_x / float(max(1, w - 1)) - 0.5
    ny = grid_y / float(max(1, h - 1)) - 0.5
    tilt = float(coeffs[1]) * nx + float(coeffs[2]) * ny
    tilt = np.clip(tilt, -35.0, 35.0)
    return np.clip(l_raw - tilt, 0.0, 255.0)


def _prepare_image(image_bytes: bytes, target_long_side: int = 768) -> Dict[str, Any]:
    arr = np.frombuffer(image_bytes, np.uint8)
    bgr_orig = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr_orig is None or bgr_orig.size == 0:
        raise ValueError("Invalid image data")

    orig_h, orig_w = bgr_orig.shape[:2]
    # Preserve native resolution when within [400, 768]; otherwise scale proportionally
    if max(orig_h, orig_w) > target_long_side:
        scale = target_long_side / float(max(orig_h, orig_w))
        interp = cv2.INTER_AREA
    elif max(orig_h, orig_w) < 400:
        scale = 512.0 / float(max(orig_h, orig_w))
        interp = cv2.INTER_LINEAR
    else:
        scale = 1.0
        interp = cv2.INTER_LINEAR

    new_w = max(128, int(round(orig_w * scale)))
    new_h = max(128, int(round(orig_h * scale)))
    bgr = cv2.resize(bgr_orig, (new_w, new_h), interpolation=interp) if scale != 1.0 else bgr_orig

    lab_raw = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)

    l_raw = lab_raw[:, :, 0]
    a_raw = lab_raw[:, :, 1]
    b_raw = lab_raw[:, :, 2]

    bw = max(6, int(round(min(new_h, new_w) * 0.10)))
    border_mask = np.zeros((new_h, new_w), dtype=bool)
    border_mask[:bw, :] = True
    border_mask[-bw:, :] = True
    border_mask[:, :bw] = True
    border_mask[:, -bw:] = True

    grad_mag_raw = np.sqrt(
        cv2.Sobel(l_raw, cv2.CV_32F, 1, 0, ksize=3) ** 2
        + cv2.Sobel(l_raw, cv2.CV_32F, 0, 1, ksize=3) ** 2
    )
    b_grads = grad_mag_raw[border_mask]
    cutoff = float(np.percentile(b_grads, 70)) if b_grads.size else 15.0
    smooth_border = border_mask & (grad_mag_raw <= max(cutoff, 12.0))

    l_plane = _fit_border_illumination(l_raw, smooth_border)
    clahe = cv2.createCLAHE(clipLimit=1.3, tileGridSize=(8, 8))
    l_clahe = clahe.apply(np.clip(l_plane, 0, 255).astype(np.uint8)).astype(np.float32)
    l_norm = np.clip(0.55 * l_plane + 0.45 * l_clahe, 0.0, 255.0)

    # Measure quadrant border asymmetry AFTER linear illumination tilt removal:
    # smooth smartphone lighting tilts flatten cleanly, whereas split backgrounds/vignettes persist.
    top_med = np.array([float(np.median(c[:bw, :])) for c in (l_plane, a_raw, b_raw)])
    bot_med = np.array([float(np.median(c[-bw:, :])) for c in (l_plane, a_raw, b_raw)])
    left_med = np.array([float(np.median(c[:, :bw])) for c in (l_plane, a_raw, b_raw)])
    right_med = np.array([float(np.median(c[:, -bw:])) for c in (l_plane, a_raw, b_raw)])
    border_quad_asymmetry = float(
        max(
            np.linalg.norm(left_med - right_med),
            np.linalg.norm(top_med - bot_med),
        )
    )

    # Edge-local focus sharpness & exposure audit (never drops to 0 on sparse crisp prints)
    lap_full = np.abs(cv2.Laplacian(l_raw, cv2.CV_32F, ksize=3))
    edge_px = grad_mag_raw > 10.0
    focus_lap_edge75 = float(np.percentile(lap_full[edge_px], 75)) if int(np.sum(edge_px)) >= 20 else 45.0
    overexposed_pct = float(np.mean(l_raw >= 248.0) * 100.0)
    underexposed_pct = float(np.mean(l_raw <= 10.0) * 100.0)

    return {
        "bgr": bgr,
        "width": new_w,
        "height": new_h,
        "scale_factor": float(max(new_w, new_h)) / 512.0,
        "orig_size": (orig_w, orig_h),
        "l_raw": l_raw,
        "a_raw": a_raw,
        "b_raw": b_raw,
        "l_plane": l_plane,
        "l_norm": l_norm,
        "hsv": hsv,
        "smooth_border": smooth_border,
        "border_de_spread": round(border_quad_asymmetry, 2),
        "focus_lap_edge75": round(focus_lap_edge75, 2),
        "overexposed_pct": round(overexposed_pct, 2),
        "underexposed_pct": round(underexposed_pct, 2),
    }


def _odd_k(base_px: int, scale: float) -> int:
    val = max(3, int(round(base_px * scale)))
    return val if val % 2 == 1 else val + 1


def _segment_printed_regions(prep: Dict[str, Any]) -> Dict[str, Any]:
    l_plane: np.ndarray = prep["l_plane"]
    l_norm: np.ndarray = prep["l_norm"]
    a_raw: np.ndarray = prep["a_raw"]
    b_raw: np.ndarray = prep["b_raw"]
    smooth_border: np.ndarray = prep["smooth_border"]
    sf: float = prep["scale_factor"]
    h, w = l_plane.shape

    l_sub = float(np.median(l_plane[smooth_border]))
    a_sub = float(np.median(a_raw[smooth_border]))
    b_sub = float(np.median(b_raw[smooth_border]))

    delta_e = np.sqrt(
        (l_plane - l_sub) ** 2
        + 1.3 * (a_raw - a_sub) ** 2
        + 1.3 * (b_raw - b_sub) ** 2
    )

    grad_mag = np.sqrt(
        cv2.Sobel(l_norm, cv2.CV_32F, 1, 0, ksize=3) ** 2
        + cv2.Sobel(l_norm, cv2.CV_32F, 0, 1, ksize=3) ** 2
    )

    de_u8 = np.clip(delta_e, 0, 255).astype(np.uint8)
    otsu_val, _ = cv2.threshold(de_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    seg_thresh = max(16.0, float(otsu_val))
    raw_print = delta_e >= seg_thresh

    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(5, sf), _odd_k(5, sf)))
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    print_u8 = cv2.morphologyEx(raw_print.astype(np.uint8) * 255, cv2.MORPH_CLOSE, k5)
    print_u8 = cv2.morphologyEx(print_u8, cv2.MORPH_OPEN, k3)

    min_comp_area = max(35, int(h * w * 0.0025))
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(print_u8, connectivity=8)
    clean_print = np.zeros((h, w), dtype=bool)
    for lbl in range(1, num_labels):
        if int(stats[lbl, cv2.CC_STAT_AREA]) >= min_comp_area:
            clean_print |= labels == lbl

    # Fill enclosed internal voids (up to 1.2% of image) directly without extra closing
    # so narrow decorative floral background channels stay open.
    max_hole_area = max(350, int(h * w * 0.012))
    clean_u8 = clean_print.astype(np.uint8) * 255
    contours_c, hierarchy_c = cv2.findContours(clean_u8, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    filled_u8 = clean_u8.copy()
    if hierarchy_c is not None and len(contours_c) > 0:
        for idx, hier in enumerate(hierarchy_c[0]):
            if hier[3] != -1 and cv2.contourArea(contours_c[idx]) <= max_hole_area:
                cv2.drawContours(filled_u8, contours_c, idx, (255.0,), cv2.FILLED)
    clean_print = filled_u8 > 0

    print_ratio = float(np.mean(clean_print))

    if print_ratio < 0.025 and float(np.percentile(delta_e, 95)) >= 10.0:
        faint_mask = delta_e >= max(8.5, float(np.percentile(delta_e, 72)))
        faint_u8 = cv2.morphologyEx(faint_mask.astype(np.uint8) * 255, cv2.MORPH_CLOSE, k5)
        clean_print = faint_u8 > 0
        print_ratio = float(np.mean(clean_print))

    k_er7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(7, sf), _odd_k(7, sf)))
    eroded_7 = cv2.erode(clean_print.astype(np.uint8) * 255, k_er7) > 0
    eroded_5 = cv2.erode(clean_print.astype(np.uint8) * 255, k5) > 0
    eroded_3 = cv2.erode(clean_print.astype(np.uint8) * 255, k3) > 0
    if np.sum(eroded_7) >= max(40, int(np.sum(clean_print) * 0.25)):
        print_interior = eroded_7
    elif np.sum(eroded_3) >= 25:
        print_interior = eroded_3
    else:
        print_interior = clean_print

    strict_core = eroded_7 if np.sum(eroded_7) >= 120 else (eroded_5 if np.sum(eroded_5) >= 80 else print_interior)

    k_outer = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(29, sf), _odd_k(29, sf)))
    k_guard = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    dilated_outer = cv2.dilate(clean_print.astype(np.uint8) * 255, k_outer) > 0
    dilated_guard = cv2.dilate(clean_print.astype(np.uint8) * 255, k_guard) > 0
    margin_mask = dilated_outer & (~dilated_guard)

    bg_mask = (~clean_print) & (~margin_mask)
    if np.sum(bg_mask) < 50:
        bg_mask = ~clean_print

    return {
        "m_print": clean_print,
        "m_interior": print_interior,
        "m_core": strict_core,
        "m_margin": margin_mask,
        "m_bg": bg_mask,
        "printed_area_pct": round(print_ratio * 100.0, 2),
        "substrate_lab": (l_sub, a_sub, b_sub),
        "delta_e": delta_e,
        "grad_mag": grad_mag,
    }


def _extract_contour_boxes(
    mask: np.ndarray,
    img_w: int,
    img_h: int,
    dilate_size: int = 9,
    max_boxes: int = 3,
    fallback_mask: np.ndarray | None = None,
) -> Tuple[Dict[str, float], List[Dict[str, float]]]:
    target = mask if np.sum(mask) >= 6 else (fallback_mask if fallback_mask is not None else mask)
    if np.sum(target) == 0:
        return {"x": 15.0, "y": 15.0, "w": 70.0, "h": 70.0}, []

    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate_size, dilate_size))
    grouped = cv2.dilate(target.astype(np.uint8) * 255, k)
    contours, _ = cv2.findContours(grouped, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        ys, xs = np.where(target)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
        box = _to_pct_bbox(x0, y0, max(8, x1 - x0), max(8, y1 - y0), img_w, img_h)
        return box, [box]

    scored: List[Tuple[float, Tuple[int, int, int, int]]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        mass = float(np.sum(target[y : y + bh, x : x + bw]))
        area_bonus = float(cv2.contourArea(cnt)) * 0.05
        scored.append((mass + area_bonus, (x, y, bw, bh)))
    scored.sort(key=lambda item: item[0], reverse=True)

    boxes: List[Dict[str, float]] = []
    pad = max(4, int(min(img_w, img_h) * 0.015))
    for _, (x, y, bw, bh) in scored[:max_boxes]:
        x0 = max(0, x - pad)
        y0 = max(0, y - pad)
        bw2 = min(img_w - x0, bw + 2 * pad)
        bh2 = min(img_h - y0, bh + 2 * pad)
        boxes.append(_to_pct_bbox(x0, y0, bw2, bh2, img_w, img_h))

    return boxes[0], boxes


def _inspect_cracking_and_pinholes(
    prep: Dict[str, Any], roi: Dict[str, Any]
) -> Tuple[float, np.ndarray, Dict[str, Any], float, np.ndarray, Dict[str, Any]]:
    """
    Jointly extracts dual-polarity interior substrate discontinuities, compares against
    unprinted substrate weave-pore density, and separates Cracking vs. Pinholes.
    """
    l_u8 = np.clip(prep["l_norm"], 0, 255).astype(np.uint8)
    m_int: np.ndarray = roi["m_interior"]
    m_bg: np.ndarray = roi["m_bg"]
    delta_e: np.ndarray = roi["delta_e"]
    sf: float = prep["scale_factor"]
    h, w = l_u8.shape

    if np.sum(m_int) < 40:
        empty = np.zeros((h, w), dtype=bool)
        return 0.0, empty, {"crackComponents": 0, "crackAreaPct": 0.0}, 0.0, empty, {"pinholeCount": 0, "pinholeAreaPct": 0.0}

    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(5, sf), _odd_k(5, sf)))
    k9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(9, sf), _odd_k(9, sf)))
    k15 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_k(15, sf), _odd_k(15, sf)))
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    bh = np.maximum(
        cv2.morphologyEx(l_u8, cv2.MORPH_BLACKHAT, k5),
        np.maximum(cv2.morphologyEx(l_u8, cv2.MORPH_BLACKHAT, k9), cv2.morphologyEx(l_u8, cv2.MORPH_BLACKHAT, k15)),
    )
    th = np.maximum(
        cv2.morphologyEx(l_u8, cv2.MORPH_TOPHAT, k5),
        np.maximum(cv2.morphologyEx(l_u8, cv2.MORPH_TOPHAT, k9), cv2.morphologyEx(l_u8, cv2.MORPH_TOPHAT, k15)),
    )
    anom_resp = np.maximum(bh, th).astype(np.float32)

    median_print_de = max(12.0, float(np.median(delta_e[m_int])))
    cand = m_int & (anom_resp >= 34.0) & (delta_e < (0.84 * median_print_de))

    cand_crack = cv2.morphologyEx(cand.astype(np.uint8) * 255, cv2.MORPH_CLOSE, k3)
    num_c, lbl_c, stats_c, _ = cv2.connectedComponentsWithStats(cand_crack, connectivity=8)

    min_crack_area = max(14, int(round(14 * sf * sf)))
    min_crack_len = max(12, int(round(12 * sf)))
    crack_mask = np.zeros((h, w), dtype=bool)
    crack_comps = 0
    for lbl in range(1, num_c):
        area = int(stats_c[lbl, cv2.CC_STAT_AREA])
        bw = int(stats_c[lbl, cv2.CC_STAT_WIDTH])
        bh_box = int(stats_c[lbl, cv2.CC_STAT_HEIGHT])
        if area < min_crack_area:
            continue
        long_axis = max(bw, bh_box)
        short_axis = max(1, min(bw, bh_box))
        aspect = long_axis / float(short_axis)
        comp_bin = (lbl_c == lbl).astype(np.uint8)
        contours, _ = cv2.findContours(comp_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        perim = float(cv2.arcLength(contours[0], True)) if contours else float(long_axis * 2)
        non_circ = (perim * perim) / max(1.0, 4.0 * math.pi * float(area))
        extent = area / float(max(1, bw * bh_box))
        if (long_axis >= min_crack_len and (aspect >= 2.2 or non_circ >= 2.3)) or (long_axis >= int(round(18 * sf)) and extent < 0.45):
            crack_mask |= (lbl_c == lbl) & cand
            crack_comps += 1

    # Measure background weave-pore baseline density so coarse textiles do not inflate pinholes
    bg_spot_density = 0.0
    if np.sum(m_bg) >= 500:
        bg_cand = m_bg & (anom_resp >= 36.0)
        num_bg, _, stats_bg, _ = cv2.connectedComponentsWithStats(bg_cand.astype(np.uint8) * 255, connectivity=8)
        bg_dots = sum(
            1
            for i in range(1, num_bg)
            if 3 <= int(stats_bg[i, cv2.CC_STAT_AREA]) <= int(round(220 * sf * sf))
        )
        bg_spot_density = bg_dots / max(0.5, float(np.sum(m_bg)) / (1000.0 * sf * sf))

    pinhole_cand = cand & (~cv2.dilate(crack_mask.astype(np.uint8) * 255, k3).astype(bool))
    num_p, lbl_p, stats_p, _ = cv2.connectedComponentsWithStats(pinhole_cand.astype(np.uint8) * 255, connectivity=8)
    pinhole_mask = np.zeros((h, w), dtype=bool)
    pinhole_count = 0
    pinhole_areas: List[int] = []
    max_pin_area = int(round(220 * sf * sf))
    for lbl in range(1, num_p):
        area = int(stats_p[lbl, cv2.CC_STAT_AREA])
        bw = int(stats_p[lbl, cv2.CC_STAT_WIDTH])
        bh_box = int(stats_p[lbl, cv2.CC_STAT_HEIGHT])
        if area < 3 or area > max_pin_area:
            continue
        aspect = max(bw, bh_box) / float(max(1, min(bw, bh_box)))
        if aspect > 1.9:
            continue
        comp_bin = (lbl_p == lbl).astype(np.uint8)
        contours, _ = cv2.findContours(comp_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        perim = float(cv2.arcLength(contours[0], True)) if contours else 1.0
        circularity = (4.0 * math.pi * float(area)) / max(1.0, perim * perim)
        if circularity >= 0.48:
            pinhole_mask |= lbl_p == lbl
            pinhole_count += 1
            pinhole_areas.append(area)

    m_int_area = max(1.0, float(np.sum(m_int)))
    crack_area_pct = (float(np.sum(crack_mask)) / m_int_area) * 100.0
    pinhole_area_pct = (float(np.sum(pinhole_mask)) / m_int_area) * 100.0
    norm_kpx = max(0.25, m_int_area / (1000.0 * sf * sf))
    raw_pinhole_density = pinhole_count / norm_kpx
    excess_pinhole_density = max(0.0, raw_pinhole_density - 1.25 * bg_spot_density)

    # Guard against strictly uniform decorative dotted patterns when cracks or weave dominate
    uniform_dot_factor = 1.0
    if len(pinhole_areas) >= 8:
        cv_area = float(np.std(pinhole_areas) / max(1.0, float(np.mean(pinhole_areas))))
        if cv_area < 0.14 and pinhole_area_pct < 2.0:
            uniform_dot_factor = 0.65

    crack_strength = crack_area_pct * 8.5 + crack_comps * 1.4
    pinhole_strength = (excess_pinhole_density * 14.0 + pinhole_area_pct * 10.0) * uniform_dot_factor

    crack_score = _saturate(crack_strength, half_sat=14.0, cap=96.0)
    pinhole_score = _saturate(pinhole_strength, half_sat=14.0, cap=96.0)

    return (
        crack_score,
        crack_mask,
        {"crackComponents": crack_comps, "crackAreaPct": round(crack_area_pct, 2)},
        pinhole_score,
        pinhole_mask,
        {
            "pinholeCount": pinhole_count,
            "pinholeAreaPct": round(pinhole_area_pct, 2),
            "bgWeaveSpotDensity": round(bg_spot_density, 2),
        },
    )


def _inspect_bleeding(prep: Dict[str, Any], roi: Dict[str, Any]) -> Tuple[float, np.ndarray, Dict[str, Any]]:
    a_raw: np.ndarray = prep["a_raw"]
    b_raw: np.ndarray = prep["b_raw"]
    m_print: np.ndarray = roi["m_print"]
    m_margin: np.ndarray = roi["m_margin"]
    m_bg: np.ndarray = roi["m_bg"]
    sf: float = prep["scale_factor"]
    _, a_sub, b_sub = roi["substrate_lab"]
    h, w = a_raw.shape

    if np.sum(m_margin) < 30 or np.sum(m_print) < 40:
        return 0.0, np.zeros((h, w), dtype=bool), {"bleedHaloPct": 0.0, "radialRollOffRatio": 0.0}

    chroma_dev = np.sqrt((a_raw - a_sub) ** 2 + (b_raw - b_sub) ** 2)
    bg_chroma_std = float(np.std(chroma_dev[m_bg])) if np.sum(m_bg) >= 20 else 3.0
    lap_chroma = np.abs(cv2.Laplacian(a_raw, cv2.CV_32F, ksize=3)) + np.abs(cv2.Laplacian(b_raw, cv2.CV_32F, ksize=3))

    dist_out = cv2.distanceTransform((~m_print).astype(np.uint8), cv2.DIST_L2, 3)
    near_ring = m_margin & (dist_out >= 1.5 * sf) & (dist_out <= 4.5 * sf)
    outer_ring = m_margin & (dist_out > 4.5 * sf) & (dist_out <= 14.0 * sf)

    chroma_thresh = max(8.5, 2.3 * bg_chroma_std)
    print_chroma = np.sqrt((a_raw[m_print] - 128.0) ** 2 + (b_raw[m_print] - 128.0) ** 2)
    print_chroma_p75 = float(np.percentile(print_chroma, 75)) if print_chroma.size else 0.0
    l_print_med = float(np.median(prep["l_plane"][m_print]))
    l_sub_val = float(roi["substrate_lab"][0])
    is_dark_ink_on_light = l_print_med < (l_sub_val - 40.0)
    dye_chroma_gate = 1.0 if is_dark_ink_on_light else max(0.05, min(1.20, (print_chroma_p75 - 9.0) / 18.0))

    # Gate out globally blurred/out-of-focus photos so bokeh/motion blur does not mimic dye migration
    focus_lap_edge75 = prep["focus_lap_edge75"]
    blur_gate = max(0.25, min(1.0, (focus_lap_edge75 - 12.0) / 24.0))

    bleed_mask = m_margin & (chroma_dev >= chroma_thresh) & (lap_chroma < 32.0)
    if is_dark_ink_on_light and float(np.mean(bleed_mask)) < 0.05:
        l_halo_dev = l_sub_val - prep["l_plane"]
        lap_l = np.abs(cv2.Laplacian(prep["l_plane"], cv2.CV_32F, ksize=3))
        bleed_mask = bleed_mask | (m_margin & (l_halo_dev >= 14.0) & (lap_l < 22.0))

    bleed_halo_pct = (float(np.sum(bleed_mask)) / max(1.0, float(np.sum(m_margin)))) * 100.0

    near_mean = float(np.mean(chroma_dev[near_ring])) if np.sum(near_ring) > 10 else 0.0
    outer_mean = float(np.mean(chroma_dev[outer_ring])) if np.sum(outer_ring) > 10 else 0.0
    if is_dark_ink_on_light and near_mean < 6.0:
        l_dev = np.maximum(0.0, l_sub_val - prep["l_plane"])
        near_mean = float(np.mean(l_dev[near_ring])) if np.sum(near_ring) > 10 else 0.0
        outer_mean = float(np.mean(l_dev[outer_ring])) if np.sum(outer_ring) > 10 else 0.0
    rolloff_persist = (outer_mean / max(1.0, near_mean)) if near_mean > 5.0 else 0.0

    raw_strength = (
        bleed_halo_pct * 2.3
        + max(0.0, outer_mean - chroma_thresh * 0.5) * 1.9
        + rolloff_persist * 24.0
    ) * dye_chroma_gate * blur_gate
    score = _saturate(raw_strength, half_sat=24.0, cap=96.0)
    return score, bleed_mask, {
        "bleedHaloPct": round(bleed_halo_pct, 2),
        "radialRollOffRatio": round(rolloff_persist, 3),
        "bleedFocusGate": round(blur_gate, 2),
    }


def _inspect_fading(prep: Dict[str, Any], roi: Dict[str, Any]) -> Tuple[float, np.ndarray, Dict[str, Any]]:
    l_raw: np.ndarray = prep["l_raw"]
    a_raw: np.ndarray = prep["a_raw"]
    b_raw: np.ndarray = prep["b_raw"]
    hsv: np.ndarray = prep["hsv"]
    m_print: np.ndarray = roi["m_print"]
    m_bg: np.ndarray = roi["m_bg"]

    contrast_std = float(np.std(l_raw))

    if np.sum(m_print) >= 40:
        mean_sat = float(np.mean(hsv[:, :, 1][m_print]) / 255.0 * 100.0)
        l_p = float(np.median(l_raw[m_print]))
        a_p = float(np.median(a_raw[m_print]))
        b_p = float(np.median(b_raw[m_print]))
        chroma_print = np.sqrt((a_raw[m_print] - 128.0) ** 2 + (b_raw[m_print] - 128.0) ** 2)
        c_p90 = float(np.percentile(chroma_print, 90))
        l_span = float(np.percentile(l_raw[m_print], 90) - np.percentile(l_raw[m_print], 10))
    else:
        mean_sat = float(np.mean(hsv[:, :, 1]) / 255.0 * 100.0)
        l_p = float(np.mean(l_raw))
        a_p = float(np.mean(a_raw))
        b_p = float(np.mean(b_raw))
        chroma_all = np.sqrt((a_raw - 128.0) ** 2 + (b_raw - 128.0) ** 2)
        c_p90 = float(np.percentile(chroma_all, 90))
        l_span = float(np.percentile(l_raw, 90) - np.percentile(l_raw, 10))

    l_sub_raw = float(np.median(l_raw[m_bg])) if np.sum(m_bg) >= 20 else l_p
    a_sub_raw = float(np.median(a_raw[m_bg])) if np.sum(m_bg) >= 20 else a_p
    b_sub_raw = float(np.median(b_raw[m_bg])) if np.sum(m_bg) >= 20 else b_p

    print_sub_de = math.sqrt((l_p - l_sub_raw) ** 2 + (a_p - a_sub_raw) ** 2 + (b_p - b_sub_raw) ** 2)

    is_crisp_achromatic = c_p90 < 14.0 and print_sub_de >= 62.0 and contrast_std >= 38.0
    if is_crisp_achromatic:
        score = 6.0
    else:
        chroma_deficit = max(0.0, (28.0 - c_p90) * 1.35)
        contrast_deficit = max(0.0, (34.0 - contrast_std) * 1.85)
        sep_deficit = max(0.0, (55.0 - print_sub_de) * 1.15)
        sat_deficit = max(0.0, (26.0 - mean_sat) * 1.10)
        span_deficit = max(0.0, (42.0 - l_span) * 0.70) if (c_p90 < 28.0 or print_sub_de < 65.0) else 0.0
        strength = (
            chroma_deficit * 0.55
            + contrast_deficit * 0.85
            + sep_deficit * 0.80
            + sat_deficit * 0.50
            + span_deficit * 0.45
        )
        score = _saturate(strength, half_sat=24.0, cap=96.0)

    fade_mask = m_print if np.sum(m_print) >= 40 else np.ones_like(m_print, dtype=bool)
    return score, fade_mask, {
        "printChromaP90": round(c_p90, 2),
        "printSubstrateDeltaE": round(print_sub_de, 2),
        "meanSaturation": round(mean_sat, 1),
        "contrastStd": round(contrast_std, 1),
    }


def _inspect_uneven_coverage(
    prep: Dict[str, Any],
    roi: Dict[str, Any],
    crack_score: float,
    pinhole_score: float,
) -> Tuple[float, np.ndarray, Dict[str, Any]]:
    l_plane: np.ndarray = prep["l_plane"]
    a_raw: np.ndarray = prep["a_raw"]
    b_raw: np.ndarray = prep["b_raw"]
    m_core: np.ndarray = roi["m_core"]
    delta_e: np.ndarray = roi["delta_e"]
    h, w = l_plane.shape

    if np.sum(m_core) < 120:
        return 0.0, np.zeros((h, w), dtype=bool), {"intraInkDispersion": 0.0, "inkLuminanceStd": 0.0}

    q_a = (a_raw // 24).astype(np.int32)
    q_b = (b_raw // 24).astype(np.int32)
    hue_codes = q_a * 100 + q_b

    core_codes = hue_codes[m_core]
    uniq, counts = np.unique(core_codes, return_counts=True)
    top_idx = int(np.argmax(counts))
    dom_code = int(uniq[top_idx])
    dom_a = dom_code // 100
    dom_b = dom_code % 100
    same_hue_core = m_core & (np.abs(q_a - dom_a) <= 1) & (np.abs(q_b - dom_b) <= 1)
    if float(np.sum(same_hue_core)) < max(80.0, float(np.sum(m_core)) * 0.20):
        same_hue_core = m_core

    grid = 16
    bh = max(4, h // grid)
    bw = max(4, w // grid)
    block_l_means: List[float] = []
    block_de_means: List[float] = []
    hotspot_mask = np.zeros((h, w), dtype=bool)
    cluster_med_de = float(np.median(delta_e[same_hue_core]))

    cell_records: List[Tuple[int, int, int, int, float]] = []
    for gy in range(grid):
        y0 = gy * bh
        y1 = h if gy == grid - 1 else (gy + 1) * bh
        for gx in range(grid):
            x0 = gx * bw
            x1 = w if gx == grid - 1 else (gx + 1) * bw
            cell_mask = same_hue_core[y0:y1, x0:x1]
            if float(np.mean(cell_mask)) >= 0.65 and int(np.sum(cell_mask)) >= 20:
                m_l = float(np.mean(l_plane[y0:y1, x0:x1][cell_mask]))
                m_de = float(np.mean(delta_e[y0:y1, x0:x1][cell_mask]))
                block_l_means.append(m_l)
                block_de_means.append(m_de)
                cell_records.append((y0, y1, x0, x1, m_de))

    if len(block_de_means) >= 4:
        de_arr = np.array(block_de_means, dtype=np.float32)
        l_arr = np.array(block_l_means, dtype=np.float32)
        de_iqr = float(np.percentile(de_arr, 85) - np.percentile(de_arr, 15))
        l_std = float(np.std(l_arr))
        for y0, y1, x0, x1, m_de in cell_records:
            if abs(m_de - cluster_med_de) > max(12.0, de_iqr * 0.40):
                hotspot_mask[y0:y1, x0:x1] |= same_hue_core[y0:y1, x0:x1]
    else:
        de_iqr = float(np.percentile(delta_e[same_hue_core], 85) - np.percentile(delta_e[same_hue_core], 15))
        l_std = float(np.std(l_plane[same_hue_core]))
        hotspot_mask = same_hue_core & (np.abs(delta_e - cluster_med_de) > max(14.0, de_iqr * 0.45))

    discrete_dampener = max(0.25, 1.0 - max(crack_score, pinhole_score) * 0.009)
    strength = (max(0.0, de_iqr - 19.0) * 2.3 + max(0.0, l_std - 9.5) * 2.9) * discrete_dampener
    score = _saturate(strength, half_sat=24.0, cap=95.0)
    return score, hotspot_mask, {
        "intraInkDispersion": round(de_iqr, 2),
        "inkLuminanceStd": round(l_std, 2),
    }


def detect_textile_defect(image_bytes: bytes, production_params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pure Non-ML OpenCV + NumPy print defect inspection pipeline.
    Returns visual evidence scores, possible defect classification, severity, and contour bbox.
    """
    prep = _prepare_image(image_bytes, target_long_side=768)
    roi = _segment_printed_regions(prep)
    img_w, img_h = prep["width"], prep["height"]

    crack_score, crack_mask, crack_meta, pinhole_score, pinhole_mask, pinhole_meta = _inspect_cracking_and_pinholes(prep, roi)
    bleed_score, bleed_mask, bleed_meta = _inspect_bleeding(prep, roi)
    fade_score, fade_mask, fade_meta = _inspect_fading(prep, roi)
    uneven_score, uneven_mask, uneven_meta = _inspect_uneven_coverage(prep, roi, crack_score, pinhole_score)

    temp = float(production_params.get("temperature_c") or 165.0)
    curing = float(production_params.get("curing_time_sec") or 90.0)
    pressure = float(production_params.get("printing_pressure_bar") or 2.5)

    if crack_score >= 22.0 and (temp < 163.0 or curing < 75.0):
        crack_score = min(97.0, crack_score + 6.0)
    if bleed_score >= 22.0 and pressure > 3.1:
        bleed_score = min(97.0, bleed_score + 6.0)
    if fade_score >= 22.0 and (temp > 184.0 or curing > 120.0):
        fade_score = min(97.0, fade_score + 6.0)
    if uneven_score >= 22.0 and pressure < 2.0:
        uneven_score = min(97.0, uneven_score + 6.0)

    candidates = [
        ("Cracking", crack_score, crack_mask, crack_meta),
        ("Bleeding", bleed_score, bleed_mask, bleed_meta),
        ("Fading", fade_score, fade_mask, fade_meta),
        ("Pinholes", pinhole_score, pinhole_mask, pinhole_meta),
        ("Uneven Coverage", uneven_score, uneven_mask, uneven_meta),
    ]
    candidates.sort(key=lambda item: item[1], reverse=True)

    top_type, top_score, top_mask, _ = candidates[0]
    second_score = candidates[1][1]
    signal_margin = round(max(0.0, top_score - second_score), 1)

    max_de_p95 = float(np.percentile(roi["delta_e"], 95))
    insufficient_print = roi["printed_area_pct"] < 2.0 and max_de_p95 < 16.0
    severe_background_mix = prep["border_de_spread"] >= 45.0
    severe_blur_frame = prep["focus_lap_edge75"] < 18.0 and top_score < 60.0
    severe_exposure = (prep["overexposed_pct"] >= 35.0 or prep["underexposed_pct"] >= 55.0) and top_score < 65.0
    borderline_zone = (
        DEFECT_SEVERITY_THRESHOLDS["uncertain_low"] <= top_score < DEFECT_SEVERITY_THRESHOLDS["uncertain_high"]
    )
    ambiguous_tie = (
        DEFECT_SEVERITY_THRESHOLDS["detect"] <= top_score < 42.0 and signal_margin < 3.5
    )

    secondary_defects: List[Dict[str, Any]] = []
    uncertain_reason: str | None = None

    if insufficient_print:
        defect_detected = False
        defect_type = "Uncertain"
        severity = "Uncertain"
        confidence = round(max(45.0, min(68.0, 58.0 - max_de_p95 * 0.4)), 1)
        bbox = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}
        secondary_boxes: List[Dict[str, float]] = []
        defect_area_pct = 0.0
        uncertain_reason = (
            "Insufficient printed motif contrast (<2% printed area detected); photo may depict unprinted fabric or uniform surface."
        )
    elif severe_background_mix or severe_blur_frame or severe_exposure:
        defect_detected = False
        defect_type = "Uncertain"
        severity = "Uncertain"
        confidence = round(max(45.0, min(65.0, 52.0 + signal_margin * 0.4)), 1)
        bbox = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}
        secondary_boxes = []
        defect_area_pct = 0.0
        reasons: List[str] = []
        if severe_background_mix:
            reasons.append(f"asymmetric outer border illumination/color (DeltaE={prep['border_de_spread']}) indicating non-garment background or vignette")
        if severe_blur_frame:
            reasons.append(f"low edge focus sharpness (Edge Laplacian P75={prep['focus_lap_edge75']})")
        if severe_exposure:
            reasons.append(f"extreme exposure clipping (over={prep['overexposed_pct']}%, under={prep['underexposed_pct']}%)")
        uncertain_reason = "Unreliable capture framing or lighting: " + "; ".join(reasons) + ". Retake a focused close-up framed on unprinted garment cloth."
    elif borderline_zone or ambiguous_tie:
        defect_detected = False
        defect_type = "Uncertain"
        severity = "Uncertain"
        confidence = round(min(69.5, max(48.0, 48.0 + signal_margin * 2.5)), 1)
        bbox, secondary_boxes = _extract_contour_boxes(
            top_mask,
            img_w=img_w,
            img_h=img_h,
            dilate_size=13,
            fallback_mask=roi["m_print"],
        )
        print_px = max(1, int(np.sum(roi["m_print"])))
        defect_area_pct = round(min(100.0, (float(np.sum(top_mask)) / float(print_px)) * 100.0), 2)
        uncertain_reason = (
            f"Borderline visual evidence near detection threshold (top={round(top_score, 1)}, margin={signal_margin}); manual review recommended."
        )
    elif top_score < DEFECT_SEVERITY_THRESHOLDS["uncertain_low"]:
        defect_detected = False
        defect_type = "No Defect"
        severity = "None"
        confidence = min(97.5, round(82.0 + (DEFECT_SEVERITY_THRESHOLDS["detect"] - top_score) * 0.45, 1))
        bbox = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}
        secondary_boxes = []
        defect_area_pct = 0.0
    else:
        defect_detected = True
        defect_type = top_type
        severity = _score_to_severity(top_score)
        confidence = min(97.5, max(58.0, round(55.0 + top_score * 0.36 + signal_margin * 0.18, 1)))
        bbox, secondary_boxes = _extract_contour_boxes(
            top_mask,
            img_w=img_w,
            img_h=img_h,
            dilate_size=11 if top_type in ("Cracking", "Pinholes") else 15,
            fallback_mask=roi["m_print"],
        )
        print_px = max(1, int(np.sum(roi["m_print"])))
        defect_area_pct = round(min(100.0, (float(np.sum(top_mask)) / float(print_px)) * 100.0), 2)

        top_dilated = cv2.dilate(
            top_mask.astype(np.uint8) * 255,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
        ) > 0
        for sec_type, sec_score, sec_mask, sec_meta in candidates[1:]:
            if sec_score < SECONDARY_DEFECT_MIN_SCORE or len(secondary_defects) >= 2:
                continue
            if {top_type, sec_type} == {"Cracking", "Pinholes"}:
                sec_px = max(1, int(np.sum(sec_mask)))
                overlap_ratio = float(np.sum(sec_mask & top_dilated)) / float(sec_px)
                if overlap_ratio >= 0.35:
                    continue
                if sec_type == "Pinholes" and int(sec_meta.get("pinholeCount", 0)) < 12:
                    continue
                if sec_type == "Cracking" and int(sec_meta.get("crackComponents", 0)) < 3:
                    continue
            if sec_type == "Uneven Coverage" and top_type in ("Cracking", "Pinholes"):
                if sec_score < 48.0 or float(sec_meta.get("intraInkDispersion", 0.0)) < 24.0:
                    continue

            sec_box, _ = _extract_contour_boxes(
                sec_mask,
                img_w=img_w,
                img_h=img_h,
                dilate_size=11 if sec_type in ("Cracking", "Pinholes") else 15,
                max_boxes=1,
                fallback_mask=roi["m_print"],
            )
            sec_area_pct = round(min(100.0, (float(np.sum(sec_mask)) / float(print_px)) * 100.0), 2)
            secondary_defects.append({
                "defectType": sec_type,
                "score": round(sec_score, 1),
                "severity": _score_to_severity(sec_score),
                "areaPct": sec_area_pct,
                "bbox": sec_box,
            })

    edge_density_pct = round(float(np.mean(roi["grad_mag"] > 65.0) * 100.0), 2)

    return {
        "defectDetected": defect_detected,
        "defectType": defect_type,
        "confidencePct": confidence,
        "severity": severity,
        "bbox": bbox,
        "secondaryDefects": secondary_defects,
        "cvMetrics": {
            "crackScore": round(crack_score, 1),
            "bleedScore": round(bleed_score, 1),
            "fadeScore": round(fade_score, 1),
            "pinholeScore": round(pinhole_score, 1),
            "unevenScore": round(uneven_score, 1),
            "meanSaturation": fade_meta["meanSaturation"],
            "contrastStd": fade_meta["contrastStd"],
            "edgeDensityPct": edge_density_pct,
            "printedAreaPct": roi["printed_area_pct"],
            "defectAreaPct": defect_area_pct,
            "printSubstrateDeltaE": fade_meta["printSubstrateDeltaE"],
            "secondaryDefectBoxes": secondary_boxes,
            "secondaryDefects": secondary_defects,
            "fallbackUsed": False,
            "scoreType": "non_ml_algorithmic_evidence_score",
            "calibrationStatus": "uncalibrated_heuristic_thresholds",
            "calibrationNote": "Algorithmic CV feature score (0-100) and signal margin; not a calibrated statistical probability.",
            "signalMargin": signal_margin,
            "severityThresholds": DEFECT_SEVERITY_THRESHOLDS,
            "uncertainReason": uncertain_reason,
            "qualityAudit": {
                "borderQuadAsymmetry": prep["border_de_spread"],
                "focusLapEdge75": prep["focus_lap_edge75"],
                "overexposedPct": prep["overexposed_pct"],
                "underexposedPct": prep["underexposed_pct"],
            },
            "algorithmEvidence": {
                **crack_meta,
                **pinhole_meta,
                **bleed_meta,
                **uneven_meta,
                "printChromaP90": fade_meta["printChromaP90"],
            },
        },
        "engine": "python-fastapi-opencv",
    }
