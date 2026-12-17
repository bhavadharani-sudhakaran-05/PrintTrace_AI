"""
Module 5: Historical Case Matching & Recurring Failure Pattern Analysis
Compares a current production batch & defect against historical batch records
using normalized numeric process distance (Scikit-learn StandardScaler) +
categorical matching (defect_type, ink_type, fabric_type).
"""

from collections import Counter
from typing import Any, Dict, List
import numpy as np
from sklearn.preprocessing import StandardScaler

NUMERIC_FIELDS = [
    "temperature_c",
    "curing_time_sec",
    "printing_pressure_bar",
    "mesh_count",
    "ambient_humidity_pct",
]


def _extract_numeric_vector(record: Dict[str, Any]) -> List[float]:
    defaults: Dict[str, float] = {
        "temperature_c": 165.0,
        "curing_time_sec": 90.0,
        "printing_pressure_bar": 2.5,
        "mesh_count": 120.0,
        "ambient_humidity_pct": 55.0,
    }
    vec: List[float] = []
    for k in NUMERIC_FIELDS:
        val = record.get(k)
        vec.append(float(val) if val is not None else defaults[k])
    return vec


def match_historical_cases(
    current_batch: Dict[str, Any],
    historical_records: List[Dict[str, Any]],
    top_k: int = 5,
) -> Dict[str, Any]:
    """
    Finds the most similar prior defective batches and summarizes recurring patterns.
    """
    defect_type = str(current_batch.get("defect_type") or "")
    same_defect = [
        r for r in historical_records
        if str(r.get("defect_type") or "") == defect_type and r.get("defect_detected", True)
    ]

    if not same_defect:
        return {
            "recurring_count": 0,
            "recurring_alert": f"No prior {defect_type} cases recorded in the provided batch history.",
            "causation_disclaimer": "Historical similarity reflects parameter proximity only and does not prove the same root cause without physical inspection.",
            "similar_batches": [],
            "dominant_ink_fabric": None,
        }

    # Build matrix: row 0 = current_batch, rows 1..N = same_defect historical batches
    matrix = np.array(
        [_extract_numeric_vector(current_batch)] + [_extract_numeric_vector(r) for r in same_defect],
        dtype=np.float64,
    )

    if len(same_defect) >= 2:
        scaled = StandardScaler().fit_transform(matrix)
    else:
        scaled = matrix - matrix[0]

    cur_vec = scaled[0]
    scored = []
    for idx, rec in enumerate(same_defect, start=1):
        dist = float(np.linalg.norm(cur_vec - scaled[idx]))
        numeric_sim = 1.0 / (1.0 + dist)  # (0, 1]

        cat_bonus = 0.0
        if str(rec.get("ink_type") or "").lower() == str(current_batch.get("ink_type") or "").lower():
            cat_bonus += 0.20
        if str(rec.get("fabric_type") or "").lower() == str(current_batch.get("fabric_type") or "").lower():
            cat_bonus += 0.15

        similarity_pct = round(min(99.0, (0.65 * numeric_sim + cat_bonus) * 100.0), 1)
        scored.append({
            "batch_code": rec.get("batch_code"),
            "defect_type": rec.get("defect_type"),
            "ink_type": rec.get("ink_type"),
            "fabric_type": rec.get("fabric_type"),
            "temperature_c": rec.get("temperature_c"),
            "curing_time_sec": rec.get("curing_time_sec"),
            "printing_pressure_bar": rec.get("printing_pressure_bar"),
            "primary_action": rec.get("primary_action"),
            "status": rec.get("status"),
            "similarity_pct": similarity_pct,
        })

    scored.sort(key=lambda x: x["similarity_pct"], reverse=True)

    combo_counts = Counter(
        (str(r.get("ink_type") or "Unknown"), str(r.get("fabric_type") or "Unknown"))
        for r in same_defect
    )
    top_combo, top_combo_cnt = combo_counts.most_common(1)[0]

    alert = (
        f"Recurring Pattern (parameter correlation only): {defect_type} appeared {len(same_defect)} time(s) previously; "
        f"most frequent combination is {top_combo[0]} on {top_combo[1]} ({top_combo_cnt} cases). "
        "Verify root cause physically before applying past fixes."
    )

    return {
        "recurring_count": len(same_defect),
        "recurring_alert": alert,
        "causation_disclaimer": "Historical similarity reflects parameter proximity only and does not prove the same root cause without physical inspection.",
        "dominant_ink_fabric": {"ink_type": top_combo[0], "fabric_type": top_combo[1], "count": top_combo_cnt},
        "similar_batches": scored[:top_k],
    }
