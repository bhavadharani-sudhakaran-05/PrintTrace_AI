"""
Phase 3 / Module 3 & 4: Explainable Rule-Based Root Cause Investigation &
Corrective Action Knowledge Base for PrintTrace AI.

Design principles:
  - Uses supplier-configurable textile-printing baseline limits from knowledge_base.json.
  - Strictly distinguishes CONFIRMED causes (directly verified against valid, measured
    production parameters) from POSSIBLE causes (plausible shop-floor hypotheses requiring
    physical verification).
  - Gracefully flags missing or physically invalid telemetry values without guessing.
  - Never trains a root-cause ML classifier without sufficient labelled production data.
"""

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

KB_PATH = Path(__file__).resolve().parent / "knowledge_base.json"
with KB_PATH.open("r", encoding="utf-8") as _f:
    KNOWLEDGE_BASE = json.load(_f)

DEFECT_CANONICAL_MAP = {
    "cracking": "Cracking",
    "bleeding": "Bleeding",
    "fading": "Fading",
    "pinholes": "Pinholes",
    "uneven_coverage": "Uneven Coverage",
    "uneven coverage": "Uneven Coverage",
    "normal": "Normal",
    "no defect": "Normal",
    "uncertain": "Uncertain",
}

PARAMETER_BOUNDS: Dict[str, Tuple[float, float]] = {
    "temperature_c": (15.0, 320.0),
    "curing_time_sec": (1.0, 1200.0),
    "printing_pressure_bar": (0.1, 10.0),
    "mesh_count": (20.0, 400.0),
    "ambient_humidity_pct": (5.0, 100.0),
    "print_speed_m_min": (0.5, 60.0),
}


def _parse_bounded_float(
    params: Dict[str, Any],
    key: str,
    audit_issues: List[Dict[str, Any]],
) -> Optional[float]:
    raw = params.get(key)
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        audit_issues.append({"parameter": key, "raw_value": raw, "status": "missing"})
        return None
    if isinstance(raw, bool):
        audit_issues.append({"parameter": key, "raw_value": raw, "status": "invalid_type"})
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        audit_issues.append({"parameter": key, "raw_value": raw, "status": "invalid_numeric"})
        return None
    if math.isnan(val) or math.isinf(val):
        audit_issues.append({"parameter": key, "raw_value": str(raw), "status": "invalid_non_finite"})
        return None
    low, high = PARAMETER_BOUNDS[key]
    if val < low or val > high:
        audit_issues.append({
            "parameter": key,
            "raw_value": val,
            "status": f"out_of_physical_range ({low}..{high})",
        })
        return None
    return val


def _parse_viscosity_cp(value: Any, audit_issues: List[Dict[str, Any]]) -> Optional[float]:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        audit_issues.append({"parameter": "ink_viscosity", "raw_value": value, "status": "missing"})
        return None
    match = re.search(r"(-?\d+(?:\.\d+)?)", str(value))
    if match:
        val = float(match.group(1))
        if 10.0 <= val <= 5000.0:
            return val
        audit_issues.append({
            "parameter": "ink_viscosity",
            "raw_value": value,
            "status": "out_of_physical_range (10..5000 cP)",
        })
        return None
    lower = str(value).lower()
    if "low" in lower:
        return 230.0
    if "high" in lower:
        return 780.0
    if "medium" in lower:
        return 450.0
    audit_issues.append({"parameter": "ink_viscosity", "raw_value": value, "status": "unrecognized_value"})
    return None


def _get_ink_window(ink_type: str) -> Dict[str, Any]:
    windows = KNOWLEDGE_BASE["ink_operating_windows"]
    if ink_type in windows:
        return windows[ink_type]
    lower = (ink_type or "").lower()
    for name, cfg in windows.items():
        if name.split()[0].lower() in lower:
            return cfg
    return windows["Reactive Ink"]


def _normalize_defect_type(defect_type: str) -> str:
    key = (defect_type or "").strip().lower()
    return DEFECT_CANONICAL_MAP.get(key, defect_type.strip())


def investigate_root_causes(defect_type: str, production_params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Produces explainable root-cause investigation separating:
      - confirmed_causes: directly violated measured process parameters
      - possible_causes: unmeasured shop-floor hypotheses requiring engineer verification
      - corrective_actions: concrete prioritized parameter adjustments
      - invalid_or_missing_parameters: telemetry fields absent or physically invalid
    """
    canonical_defect = _normalize_defect_type(defect_type)
    ink_type = str(production_params.get("ink_type") or "").strip()
    fabric_type = str(production_params.get("fabric_type") or "").strip()

    audit_issues: List[Dict[str, Any]] = []
    if not ink_type:
        audit_issues.append({"parameter": "ink_type", "raw_value": ink_type, "status": "missing"})
        ink_type = "Reactive Ink"
    if not fabric_type:
        audit_issues.append({"parameter": "fabric_type", "raw_value": fabric_type, "status": "missing"})
        fabric_type = "Cotton"

    temp_c = _parse_bounded_float(production_params, "temperature_c", audit_issues)
    curing_sec = _parse_bounded_float(production_params, "curing_time_sec", audit_issues)
    pressure_bar = _parse_bounded_float(production_params, "printing_pressure_bar", audit_issues)
    mesh_count = _parse_bounded_float(production_params, "mesh_count", audit_issues)
    humidity_pct = _parse_bounded_float(production_params, "ambient_humidity_pct", audit_issues)
    speed_m_min = _parse_bounded_float(production_params, "print_speed_m_min", audit_issues)
    viscosity_cp = _parse_viscosity_cp(production_params.get("ink_viscosity"), audit_issues)

    window = _get_ink_window(ink_type)
    plant_limits = KNOWLEDGE_BASE["plant_reference_limits"]
    playbook = KNOWLEDGE_BASE["defect_playbook"].get(canonical_defect, {})
    metadata = KNOWLEDGE_BASE["metadata"]

    if canonical_defect == "Normal":
        return {
            "defect_type": "Normal",
            "analysis_mode": "rule_based_textile_domain_v1",
            "threshold_basis": metadata["threshold_basis"],
            "confirmed_causes": [],
            "possible_causes": [],
            "corrective_actions": [
                "No defect detected and no corrective adjustment required. Continue routine QC sampling."
            ],
            "verification_tests": ["Continue standard wash-fastness & visual inspection audit."],
            "prevention_checks": ["Log batch baseline parameters as reference."],
            "invalid_or_missing_parameters": audit_issues,
            "operating_window": window,
        }

    if canonical_defect == "Uncertain":
        return {
            "defect_type": "Uncertain",
            "analysis_mode": "rule_based_textile_domain_v1",
            "threshold_basis": metadata["threshold_basis"],
            "confirmed_causes": [],
            "possible_causes": [
                {
                    "status": "hypothesis",
                    "cause": "Visual image evidence was insufficient or borderline to isolate a single printing failure.",
                    "evidence": "Inspect printed textile under uniform lighting or retake a closer top-down photograph.",
                    "confidence_basis": "Inconclusive visual threshold margin",
                }
            ],
            "corrective_actions": [
                "Retake a focused top-down photograph covering the printed region under diffuse daylight or inspection LED.",
                "Verify batch parameters manually against supplier TDS operating windows before adjusting equipment.",
            ],
            "verification_tests": ["Perform manual visual & rub/wash check on the printed motif."],
            "prevention_checks": ["Capture calibration frame with both printed design and unprinted textile margin visible."],
            "invalid_or_missing_parameters": audit_issues,
            "operating_window": window,
        }

    confirmed_causes: List[Dict[str, Any]] = []
    possible_causes: List[Dict[str, Any]] = []
    corrective_actions: List[str] = []

    # 1. Check direct ink-substrate chemical incompatibility (only when both are explicitly provided)
    has_ink = not any(i["parameter"] == "ink_type" for i in audit_issues)
    has_fabric = not any(i["parameter"] == "fabric_type" for i in audit_issues)
    if has_ink and has_fabric and any(inc.lower() in fabric_type.lower() for inc in window.get("incompatible_fabrics", [])):
        confirmed_causes.append({
            "rule_id": "INK_FABRIC_INCOMPATIBILITY",
            "status": "confirmed",
            "cause": f"{ink_type} chemical incompatibility with {fabric_type}",
            "evidence": f"{ink_type} is not chemically suited for {fabric_type} fibers without specialized binder/pre-treatment.",
            "severity": "Critical",
            "confidence_basis": "Confirmed from ink_type + fabric_type specification",
        })
        corrective_actions.append(
            f"Switch from {ink_type} to a {fabric_type}-compatible system (e.g., Plastisol or Silicone ink) or apply a compatible cross-linking primer."
        )

    # 2. Defect-specific parameter threshold rules
    if canonical_defect == "Cracking":
        if curing_sec is not None and curing_sec < window["curing_min_sec"]:
            confirmed_causes.append({
                "rule_id": "CURING_TIME_BELOW_MIN",
                "status": "confirmed",
                "cause": "Insufficient curing time",
                "evidence": f"Measured curing_time_sec={curing_sec}s is below minimum {window['curing_min_sec']}s for {ink_type}.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured curing_time_sec",
            })
            corrective_actions.append(
                f"Increase curing time from {int(curing_sec)}s to {window['curing_min_sec']}–{window['curing_min_sec'] + 15}s."
            )

        if temp_c is not None and temp_c < window["temp_min_c"]:
            confirmed_causes.append({
                "rule_id": "CURING_TEMP_BELOW_MIN",
                "status": "confirmed",
                "cause": "Low curing temperature",
                "evidence": f"Measured temperature_c={temp_c}°C is below {window['temp_min_c']}°C fusion minimum for {ink_type}.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured temperature_c",
            })
            corrective_actions.append(
                f"Raise dryer temperature from {temp_c}°C into {window['temp_min_c']}–{window['temp_max_c']}°C and verify fabric surface heat."
            )
        elif temp_c is not None and temp_c > window["temp_max_c"] + 12:
            confirmed_causes.append({
                "rule_id": "CURING_TEMP_OVERBAKE",
                "status": "confirmed",
                "cause": "Over-baking embrittlement",
                "evidence": f"Measured temperature_c={temp_c}°C exceeds {window['temp_max_c']}°C max, making cured binder brittle.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured temperature_c",
            })
            corrective_actions.append(
                f"Reduce dryer temperature from {temp_c}°C down to {window['temp_min_c']}–{window['temp_max_c']}°C."
            )

        if mesh_count is not None and mesh_count < plant_limits["mesh_min_count"]:
            confirmed_causes.append({
                "rule_id": "COARSE_MESH_OVERDEPOSIT",
                "status": "confirmed",
                "cause": "Excessive ink film thickness from coarse screen mesh",
                "evidence": f"Measured mesh_count={int(mesh_count)} deposits a thick, less-flexible ink layer (below {plant_limits['mesh_min_count']} mesh).",
                "severity": "Medium",
                "confidence_basis": "Confirmed from measured mesh_count",
            })
            corrective_actions.append("Switch to a finer mesh screen (140–156 mesh) to deposit a thinner, flexible ink layer.")

    elif canonical_defect == "Bleeding":
        if pressure_bar is not None and pressure_bar > window["pressure_max_bar"]:
            confirmed_causes.append({
                "rule_id": "PRESSURE_ABOVE_MAX",
                "status": "confirmed",
                "cause": "Excessive printing pressure driving ink laterally",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar exceeds {window['pressure_max_bar']} bar ceiling.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(
                f"Reduce squeegee pressure from {pressure_bar} bar to {window['pressure_min_bar']}–{window['pressure_max_bar']} bar."
            )

        if viscosity_cp is not None and viscosity_cp < window["viscosity_min_cp"]:
            confirmed_causes.append({
                "rule_id": "INK_VISCOSITY_TOO_LOW",
                "status": "confirmed",
                "cause": "Low ink viscosity causing capillary wicking",
                "evidence": f"Ink viscosity (~{int(viscosity_cp)} cP) is below {window['viscosity_min_cp']} cP minimum.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from recorded ink_viscosity",
            })
            corrective_actions.append(
                f"Increase ink viscosity to {window['viscosity_min_cp']}–{window['viscosity_max_cp']} cP using thickener."
            )

        if humidity_pct is not None and humidity_pct > plant_limits["ambient_humidity_max_pct"]:
            confirmed_causes.append({
                "rule_id": "HIGH_AMBIENT_HUMIDITY",
                "status": "confirmed",
                "cause": "High ambient print-room humidity slowing ink set",
                "evidence": f"Measured ambient_humidity_pct={int(humidity_pct)}% RH exceeds {plant_limits['ambient_humidity_max_pct']}% threshold.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured ambient_humidity_pct",
            })
            corrective_actions.append("Dehumidify print bay below 60% RH and add intermediate flash curing.")

    elif canonical_defect == "Fading":
        if temp_c is not None and temp_c > window["temp_max_c"] + 5:
            confirmed_causes.append({
                "rule_id": "THERMAL_PIGMENT_SCORCH",
                "status": "confirmed",
                "cause": "Thermal pigment degradation from excessive temperature",
                "evidence": f"Measured temperature_c={temp_c}°C exceeds {window['temp_max_c']}°C upper limit.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured temperature_c",
            })
            corrective_actions.append(f"Lower dryer temperature to {window['temp_min_c']}–{window['temp_max_c']}°C.")

        if curing_sec is not None and curing_sec > window["curing_max_sec"]:
            confirmed_causes.append({
                "rule_id": "EXCESSIVE_DWELL_TIME",
                "status": "confirmed",
                "cause": "Over-curing dwell time dulling print vibrancy",
                "evidence": f"Measured curing_time_sec={int(curing_sec)}s exceeds {window['curing_max_sec']}s max.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured curing_time_sec",
            })
            corrective_actions.append(
                f"Shorten curing dwell time to {window['curing_min_sec']}–{window['curing_max_sec'] - 10}s."
            )

        if pressure_bar is not None and pressure_bar < window["pressure_min_bar"]:
            confirmed_causes.append({
                "rule_id": "LOW_PRESSURE_PIGMENT_STARVATION",
                "status": "confirmed",
                "cause": "Insufficient printing pressure limiting pigment transfer",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar is below {window['pressure_min_bar']} bar minimum.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(
                f"Increase printing pressure to {window['pressure_min_bar']}–{window['pressure_max_bar']} bar."
            )

    elif canonical_defect == "Pinholes":
        if speed_m_min is not None and speed_m_min > plant_limits["print_speed_max_m_min"]:
            confirmed_causes.append({
                "rule_id": "STROKE_SPEED_AIR_ENTRAPMENT",
                "status": "confirmed",
                "cause": "High squeegee stroke speed entrapping air micro-bubbles",
                "evidence": f"Measured print_speed_m_min={speed_m_min} m/min exceeds {plant_limits['print_speed_max_m_min']} m/min limit.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured print_speed_m_min",
            })
            corrective_actions.append("Reduce print stroke speed to 10–12 m/min.")

        if pressure_bar is not None and pressure_bar < window["pressure_min_bar"]:
            confirmed_causes.append({
                "rule_id": "LOW_SHEAR_PRESSURE",
                "status": "confirmed",
                "cause": "Low squeegee shear pressure failing to collapse micro-voids",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar is below {window['pressure_min_bar']} bar.",
                "severity": "Medium",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(f"Raise squeegee pressure to {window['pressure_min_bar']}–2.6 bar.")

    elif canonical_defect == "Uneven Coverage":
        if pressure_bar is not None and (pressure_bar < window["pressure_min_bar"] or pressure_bar > window["pressure_max_bar"] + 0.6):
            confirmed_causes.append({
                "rule_id": "PRESSURE_OUT_OF_WINDOW",
                "status": "confirmed",
                "cause": "Printing pressure outside recommended transfer window",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar (recommended {window['pressure_min_bar']}–{window['pressure_max_bar']} bar).",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(
                f"Calibrate squeegee pressure to {window['pressure_min_bar']}–{window['pressure_max_bar']} bar."
            )

        if viscosity_cp is not None and viscosity_cp > window["viscosity_max_cp"]:
            confirmed_causes.append({
                "rule_id": "HIGH_VISCOSITY_MESH_STARVATION",
                "status": "confirmed",
                "cause": "High ink viscosity resisting smooth mesh flow",
                "evidence": f"Ink viscosity (~{int(viscosity_cp)} cP) exceeds {window['viscosity_max_cp']} cP ceiling.",
                "severity": "High",
                "confidence_basis": "Confirmed from recorded ink_viscosity",
            })
            corrective_actions.append("Condition ink to 24°C or add up to 2% viscosity reducer.")

    # 3. Possible causes (require physical shop-floor verification)
    for item in playbook.get("unmeasured_possible_causes", []):
        possible_causes.append({
            "status": "hypothesis",
            "cause": item,
            "evidence": "Not directly measurable from batch telemetry; verify physically on press/dryer.",
            "confidence_basis": "Possible hypothesis (textile domain playbook)",
        })

    if not corrective_actions:
        corrective_actions.extend(playbook.get("verification_tests", [])[:2])

    return {
        "defect_type": canonical_defect,
        "analysis_mode": "rule_based_textile_domain_v1",
        "threshold_basis": metadata["threshold_basis"],
        "confirmed_causes": confirmed_causes,
        "possible_causes": possible_causes,
        "corrective_actions": corrective_actions,
        "verification_tests": playbook.get("verification_tests", []),
        "prevention_checks": playbook.get("prevention_checks", []),
        "invalid_or_missing_parameters": audit_issues,
        "operating_window": window,
    }
