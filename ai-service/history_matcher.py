"""
Phase 3B / Module 5: Historical Case Intelligence, KNN Retrieval & Solution Reuse
for PrintTrace AI.

Design principles:
  - Uses Scikit-learn NearestNeighbors (KNN) over normalized production parameters
    combined with defect_type, ink_type, and fabric_type comparisons.
  - Uses configurable similarity thresholds (min_match_pct, trusted_reuse_pct).
  - Never treats parameter similarity as proof of identical root causes.
  - Only promotes validated 'resolved' cases (is_trusted_reference=True) for
    solution reuse; unresolved or unverified cases are never promoted.
  - Never skips safety-critical root-cause and verification checks.
"""

import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from root_cause import PARAMETER_BOUNDS, _normalize_defect_type, investigate_root_causes

NUMERIC_FIELDS = [
    "temperature_c",
    "curing_time_sec",
    "printing_pressure_bar",
    "mesh_count",
    "ambient_humidity_pct",
    "print_speed_m_min",
]

NEUTRAL_DEFAULTS: Dict[str, float] = {
    "temperature_c": 165.0,
    "curing_time_sec": 90.0,
    "printing_pressure_bar": 2.5,
    "mesh_count": 120.0,
    "ambient_humidity_pct": 55.0,
    "print_speed_m_min": 12.0,
}

# Physical minimum scale per parameter so tight clusters never blow up tiny differences
MIN_DOMAIN_SCALES: Dict[str, float] = {
    "temperature_c": 12.0,
    "curing_time_sec": 20.0,
    "printing_pressure_bar": 0.6,
    "mesh_count": 30.0,
    "ambient_humidity_pct": 12.0,
    "print_speed_m_min": 3.0,
}

CAUSATION_DISCLAIMER = (
    "Historical similarity reflects production parameter proximity only and "
    "does not prove the same root cause without physical inspection."
)


@dataclass(frozen=True)
class SimilarityThresholds:
    min_match_pct: float = 60.0
    trusted_reuse_pct: float = 82.0
    top_k: int = 5


def _sanitize_params(record: Dict[str, Any]) -> Tuple[List[float], List[Dict[str, Any]]]:
    """
    Validates numeric production parameters against physical bounds.
    Returns (feature_vector, invalid_or_missing_list).
    """
    vec: List[float] = []
    issues: List[Dict[str, Any]] = []

    for key in NUMERIC_FIELDS:
        raw = record.get(key)
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            issues.append({"parameter": key, "raw_value": raw, "status": "missing"})
            vec.append(NEUTRAL_DEFAULTS[key])
            continue
        if isinstance(raw, bool):
            issues.append({"parameter": key, "raw_value": raw, "status": "invalid_type"})
            vec.append(NEUTRAL_DEFAULTS[key])
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            issues.append({"parameter": key, "raw_value": raw, "status": "invalid_numeric"})
            vec.append(NEUTRAL_DEFAULTS[key])
            continue

        if math.isnan(val) or math.isinf(val):
            issues.append({"parameter": key, "raw_value": str(raw), "status": "invalid_non_finite"})
            vec.append(NEUTRAL_DEFAULTS[key])
            continue

        low, high = PARAMETER_BOUNDS[key]
        if val < low or val > high:
            issues.append({
                "parameter": key,
                "raw_value": val,
                "status": f"out_of_physical_range ({low}..{high})",
            })
            vec.append(NEUTRAL_DEFAULTS[key])
            continue

        vec.append(val)

    return vec, issues


def _is_trusted_resolved(rec: Dict[str, Any]) -> bool:
    outcome = str(rec.get("outcome_status") or rec.get("status") or "").strip().lower()
    if "is_trusted_reference" in rec:
        return bool(rec["is_trusted_reference"]) and outcome == "resolved"
    return outcome == "resolved"


def match_historical_cases(
    current_batch: Dict[str, Any],
    historical_records: List[Dict[str, Any]],
    top_k: int = 5,
    thresholds: Optional[SimilarityThresholds] = None,
) -> Dict[str, Any]:
    """
    Retrieves the K nearest historical cases of the same defect category using
    StandardScaler + scikit-learn NearestNeighbors (KNN) plus ink/fabric matching.
    """
    cfg = thresholds or SimilarityThresholds(top_k=top_k)
    effective_k = top_k if thresholds is None else cfg.top_k

    canonical_defect = _normalize_defect_type(str(current_batch.get("defect_type") or ""))
    cur_vec, cur_issues = _sanitize_params(current_batch)

    # Penalty if query parameters are missing/invalid so incomplete records cannot spoof exact matches
    invalid_penalty = min(35.0, len(cur_issues) * 7.5)

    same_defect = [
        r for r in historical_records
        if _normalize_defect_type(str(r.get("defect_type") or "")) == canonical_defect
        and r.get("defect_detected", True)
    ]

    if not same_defect:
        return {
            "defect_type": canonical_defect,
            "recurring_count": 0,
            "recurring_alert": f"No prior {canonical_defect} cases recorded in the provided batch history.",
            "causation_disclaimer": CAUSATION_DISCLAIMER,
            "query_parameter_issues": cur_issues,
            "thresholds": {
                "min_match_pct": cfg.min_match_pct,
                "trusted_reuse_pct": cfg.trusted_reuse_pct,
            },
            "similar_batches": [],
            "trusted_candidates": [],
            "dominant_ink_fabric": None,
        }

    hist_vectors: List[List[float]] = []
    hist_issues_list: List[List[Dict[str, Any]]] = []
    for rec in same_defect:
        hv, hi = _sanitize_params(rec)
        hist_vectors.append(hv)
        hist_issues_list.append(hi)

    matrix = np.array([cur_vec] + hist_vectors, dtype=np.float64)
    min_scales = np.array([MIN_DOMAIN_SCALES[k] for k in NUMERIC_FIELDS], dtype=np.float64)

    if len(same_defect) >= 2:
        scaler = StandardScaler().fit(matrix)
        assert scaler.mean_ is not None and scaler.scale_ is not None
        effective_scale = np.maximum(scaler.scale_, min_scales)
        scaled = (matrix - scaler.mean_) / effective_scale
    else:
        scaled = (matrix - matrix[0]) / min_scales

    k_neighbors = min(len(same_defect), max(1, effective_k))
    knn = NearestNeighbors(n_neighbors=k_neighbors, metric="euclidean")
    knn.fit(scaled[1:])
    distances, indices = knn.kneighbors([scaled[0]])

    cur_ink = str(current_batch.get("ink_type") or "").strip().lower()
    cur_fabric = str(current_batch.get("fabric_type") or "").strip().lower()

    scored: List[Dict[str, Any]] = []
    for dist_val, hist_idx in zip(distances[0], indices[0]):
        rec = same_defect[int(hist_idx)]
        rec_issues = hist_issues_list[int(hist_idx)]
        numeric_sim = 1.0 / (1.0 + float(dist_val))  # (0, 1]

        rec_ink = str(rec.get("ink_type") or "").strip().lower()
        rec_fabric = str(rec.get("fabric_type") or "").strip().lower()
        cat_bonus = 0.0
        if cur_ink and rec_ink == cur_ink:
            cat_bonus += 0.20
        if cur_fabric and rec_fabric == cur_fabric:
            cat_bonus += 0.15

        rec_penalty = min(20.0, len(rec_issues) * 5.0)
        raw_pct = (0.65 * numeric_sim + cat_bonus) * 100.0 - invalid_penalty - rec_penalty
        similarity_pct = round(max(0.0, min(99.5, raw_pct)), 1)

        trusted = _is_trusted_resolved(rec)
        outcome = str(rec.get("outcome_status") or rec.get("status") or "open").lower()

        if similarity_pct >= cfg.trusted_reuse_pct:
            band = "high"
        elif similarity_pct >= cfg.min_match_pct:
            band = "moderate"
        else:
            band = "low"

        scored.append({
            "case_code": rec.get("case_code") or rec.get("batch_code"),
            "batch_code": rec.get("batch_code"),
            "defect_type": _normalize_defect_type(str(rec.get("defect_type") or "")),
            "ink_type": rec.get("ink_type"),
            "fabric_type": rec.get("fabric_type"),
            "temperature_c": rec.get("temperature_c"),
            "curing_time_sec": rec.get("curing_time_sec"),
            "printing_pressure_bar": rec.get("printing_pressure_bar"),
            "primary_action": rec.get("primary_action") or rec.get("action_taken"),
            "action_taken": rec.get("action_taken") or rec.get("primary_action"),
            "outcome_status": outcome,
            "status": rec.get("status") or outcome,
            "is_trusted_reference": trusted,
            "similarity_pct": similarity_pct,
            "similarity_band": band,
            "knn_distance": round(float(dist_val), 4),
        })

    scored.sort(key=lambda x: x["similarity_pct"], reverse=True)
    matched = [s for s in scored if s["similarity_pct"] >= cfg.min_match_pct]
    trusted_candidates = [
        s for s in scored
        if s["is_trusted_reference"] and s["similarity_pct"] >= cfg.trusted_reuse_pct
    ]

    combo_counts = Counter(
        (str(r.get("ink_type") or "Unknown"), str(r.get("fabric_type") or "Unknown"))
        for r in same_defect
    )
    top_combo, top_combo_cnt = combo_counts.most_common(1)[0]

    alert = (
        f"Recurring Pattern (parameter correlation only): {canonical_defect} appeared {len(same_defect)} time(s) previously; "
        f"most frequent combination is {top_combo[0]} on {top_combo[1]} ({top_combo_cnt} cases). "
        "Verify root cause physically before applying past fixes."
    )

    return {
        "defect_type": canonical_defect,
        "recurring_count": len(same_defect),
        "recurring_alert": alert,
        "causation_disclaimer": CAUSATION_DISCLAIMER,
        "query_parameter_issues": cur_issues,
        "thresholds": {
            "min_match_pct": cfg.min_match_pct,
            "trusted_reuse_pct": cfg.trusted_reuse_pct,
        },
        "similar_batches": scored,
        "matched_above_threshold": matched,
        "trusted_candidates": trusted_candidates,
        "dominant_ink_fabric": {"ink_type": top_combo[0], "fabric_type": top_combo[1], "count": top_combo_cnt},
    }


def investigate_with_historical_reuse(
    current_batch: Dict[str, Any],
    historical_records: List[Dict[str, Any]],
    thresholds: Optional[SimilarityThresholds] = None,
) -> Dict[str, Any]:
    """
    Combines fresh rule-based root-cause investigation (always run, never skipping
    safety-critical checks) with KNN historical case retrieval and validated solution reuse.
    """
    cfg = thresholds or SimilarityThresholds()
    canonical_defect = _normalize_defect_type(str(current_batch.get("defect_type") or ""))

    # Safety-critical rule-based investigation ALWAYS runs first
    fresh_investigation = investigate_root_causes(canonical_defect, current_batch)
    retrieval = match_historical_cases(current_batch, historical_records, thresholds=cfg)

    trusted = retrieval.get("trusted_candidates", [])
    reused_solution_reference: Optional[Dict[str, Any]] = None
    reference_mode = "fresh_investigation_only"

    if canonical_defect != "Normal" and trusted:
        best = trusted[0]
        reference_mode = "trusted_historical_reuse"
        reused_solution_reference = {
            "source_case_code": best["case_code"],
            "source_batch_code": best["batch_code"],
            "similarity_pct": best["similarity_pct"],
            "suggested_reference_action": best["action_taken"] or best["primary_action"],
            "historical_evidence": (
                f"Previously resolved {best['defect_type']} on {best['ink_type']} / {best['fabric_type']} "
                f"({best['temperature_c']}°C, {best['curing_time_sec']}s, {best['printing_pressure_bar']} bar) "
                f"with verified outcome '{best['outcome_status']}'."
            ),
            "causation_disclaimer": CAUSATION_DISCLAIMER,
            "requires_safety_verification": True,
        }

    return {
        "defect_type": canonical_defect,
        "reference_mode": reference_mode,
        "reused_solution_reference": reused_solution_reference,
        "safety_checks_executed": True,
        "safety_verification_tests": fresh_investigation.get("verification_tests", []),
        "fresh_investigation": fresh_investigation,
        "historical_retrieval": retrieval,
    }
