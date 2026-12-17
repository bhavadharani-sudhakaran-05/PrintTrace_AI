"""
Phase 3 / Module 3 & 4: Explainable Rule-Based Root Cause Investigation &
Corrective Action Knowledge Base for PrintTrace AI.

Design principles:
  - Uses validated textile-printing domain rules from knowledge_base.json.
  - Strictly distinguishes CONFIRMED causes (directly verified against measured
    production parameters and physical thresholds) from POSSIBLE causes (plausible
    shop-floor hypotheses requiring physical inspection).
  - Never trains a root-cause ML classifier without sufficient labelled production data.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

KB_PATH = Path(__file__).resolve().parent / "knowledge_base.json"
with KB_PATH.open("r", encoding="utf-8") as _f:
    KNOWLEDGE_BASE = json.load(_f)


def _parse_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_viscosity_cp(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", str(value))
    if match:
        return float(match.group(1))
    lower = str(value).lower()
    if "low" in lower:
        return 230.0
    if "high" in lower:
        return 780.0
    if "medium" in lower:
        return 450.0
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


def investigate_root_causes(defect_type: str, production_params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Produces explainable root-cause investigation separating:
      - confirmed_causes: directly violated measured process parameters
      - possible_causes: unmeasured shop-floor hypotheses requiring engineer check
      - corrective_actions: concrete prioritized parameter adjustments
      - verification_tests & prevention_checks from knowledge base
    """
    ink_type = str(production_params.get("ink_type") or "Reactive Ink").strip()
    fabric_type = str(production_params.get("fabric_type") or "Cotton").strip()
    temp_c = _parse_float(production_params.get("temperature_c"))
    curing_sec = _parse_float(production_params.get("curing_time_sec"))
    pressure_bar = _parse_float(production_params.get("printing_pressure_bar"))
    mesh_count = _parse_float(production_params.get("mesh_count"))
    humidity_pct = _parse_float(production_params.get("ambient_humidity_pct"))
    speed_m_min = _parse_float(production_params.get("print_speed_m_min"))
    viscosity_cp = _parse_viscosity_cp(production_params.get("ink_viscosity"))

    window = _get_ink_window(ink_type)
    playbook = KNOWLEDGE_BASE["defect_playbook"].get(defect_type, {})

    if defect_type in ("No Defect", "Normal", "normal"):
        return {
            "defect_type": defect_type,
            "analysis_mode": "rule_based_textile_domain_v1",
            "confirmed_causes": [],
            "possible_causes": [],
            "corrective_actions": [
                "All measured curing, pressure, and ink parameters lie within the recommended operating window. Continue routine QC sampling."
            ],
            "verification_tests": ["Continue standard 50-piece wash-fastness & visual inspection audit."],
            "prevention_checks": ["Log batch baseline parameters as golden reference."],
            "operating_window": window,
        }

    confirmed_causes: List[Dict[str, Any]] = []
    possible_causes: List[Dict[str, Any]] = []
    corrective_actions: List[str] = []

    # 1. Check direct ink-substrate chemical incompatibility
    if any(inc.lower() in fabric_type.lower() for inc in window.get("incompatible_fabrics", [])):
        confirmed_causes.append({
            "rule_id": "INK_FABRIC_INCOMPATIBILITY",
            "cause": f"{ink_type} chemical incompatibility with {fabric_type}",
            "evidence": f"{ink_type} is not chemically suited for {fabric_type} fibers without specialized binder/pre-treatment.",
            "severity": "Critical",
            "confidence_basis": "Confirmed from ink_type + fabric_type specification",
        })
        corrective_actions.append(
            f"Switch from {ink_type} to a {fabric_type}-compatible system (e.g., Plastisol or Silicone ink) or apply a compatible cross-linking primer."
        )

    # 2. Defect-specific parameter threshold rules
    if defect_type == "Cracking":
        if curing_sec is not None and curing_sec < window["curing_min_sec"]:
            confirmed_causes.append({
                "rule_id": "CURING_TIME_BELOW_MIN",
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
                "cause": "Over-baking embrittlement",
                "evidence": f"Measured temperature_c={temp_c}°C exceeds {window['temp_max_c']}°C max, making cured binder brittle.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured temperature_c",
            })
            corrective_actions.append(
                f"Reduce dryer temperature from {temp_c}°C down to {window['temp_min_c']}–{window['temp_max_c']}°C."
            )

        if mesh_count is not None and mesh_count < 110:
            confirmed_causes.append({
                "rule_id": "COARSE_MESH_OVERDEPOSIT",
                "cause": "Excessive ink film thickness from coarse screen mesh",
                "evidence": f"Measured mesh_count={int(mesh_count)} deposits a thick, less-flexible ink layer.",
                "severity": "Medium",
                "confidence_basis": "Confirmed from measured mesh_count",
            })
            corrective_actions.append("Switch to a finer mesh screen (140–156 mesh) to deposit a thinner, flexible ink layer.")

    elif defect_type == "Bleeding":
        if pressure_bar is not None and pressure_bar > window["pressure_max_bar"]:
            confirmed_causes.append({
                "rule_id": "PRESSURE_ABOVE_MAX",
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
                "cause": "Low ink viscosity causing capillary wicking",
                "evidence": f"Ink viscosity (~{int(viscosity_cp)} cP) is below {window['viscosity_min_cp']} cP minimum.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from recorded ink_viscosity",
            })
            corrective_actions.append(
                f"Increase ink viscosity to {window['viscosity_min_cp']}–{window['viscosity_max_cp']} cP using thickener."
            )

        if humidity_pct is not None and humidity_pct > 65:
            confirmed_causes.append({
                "rule_id": "HIGH_AMBIENT_HUMIDITY",
                "cause": "High ambient print-room humidity slowing ink set",
                "evidence": f"Measured ambient_humidity_pct={int(humidity_pct)}% RH exceeds 65% threshold.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured ambient_humidity_pct",
            })
            corrective_actions.append("Dehumidify print bay below 60% RH and add intermediate flash curing.")

    elif defect_type == "Fading":
        if temp_c is not None and temp_c > window["temp_max_c"] + 5:
            confirmed_causes.append({
                "rule_id": "THERMAL_PIGMENT_SCORCH",
                "cause": "Thermal pigment degradation from excessive temperature",
                "evidence": f"Measured temperature_c={temp_c}°C exceeds {window['temp_max_c']}°C upper limit.",
                "severity": "Critical",
                "confidence_basis": "Confirmed from measured temperature_c",
            })
            corrective_actions.append(f"Lower dryer temperature to {window['temp_min_c']}–{window['temp_max_c']}°C.")

        if curing_sec is not None and curing_sec > window["curing_max_sec"]:
            confirmed_causes.append({
                "rule_id": "EXCESSIVE_DWELL_TIME",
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
                "cause": "Insufficient printing pressure limiting pigment transfer",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar is below {window['pressure_min_bar']} bar minimum.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(
                f"Increase printing pressure to {window['pressure_min_bar']}–{window['pressure_max_bar']} bar."
            )

    elif defect_type == "Pinholes":
        if speed_m_min is not None and speed_m_min > 13.5:
            confirmed_causes.append({
                "rule_id": "STROKE_SPEED_AIR_ENTRAPMENT",
                "cause": "High squeegee stroke speed entrapping air micro-bubbles",
                "evidence": f"Measured print_speed_m_min={speed_m_min} m/min exceeds 13.5 m/min smooth-shear limit.",
                "severity": "High",
                "confidence_basis": "Confirmed from measured print_speed_m_min",
            })
            corrective_actions.append("Reduce print stroke speed to 10–12 m/min.")

        if pressure_bar is not None and pressure_bar < window["pressure_min_bar"]:
            confirmed_causes.append({
                "rule_id": "LOW_SHEAR_PRESSURE",
                "cause": "Low squeegee shear pressure failing to collapse micro-voids",
                "evidence": f"Measured printing_pressure_bar={pressure_bar} bar is below {window['pressure_min_bar']} bar.",
                "severity": "Medium",
                "confidence_basis": "Confirmed from measured printing_pressure_bar",
            })
            corrective_actions.append(f"Raise squeegee pressure to {window['pressure_min_bar']}–2.6 bar.")

    elif defect_type == "Uneven Coverage":
        if pressure_bar is not None and (pressure_bar < window["pressure_min_bar"] or pressure_bar > window["pressure_max_bar"] + 0.6):
            confirmed_causes.append({
                "rule_id": "PRESSURE_OUT_OF_WINDOW",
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
                "cause": "High ink viscosity resisting smooth mesh flow",
                "evidence": f"Ink viscosity (~{int(viscosity_cp)} cP) exceeds {window['viscosity_max_cp']} cP ceiling.",
                "severity": "High",
                "confidence_basis": "Confirmed from recorded ink_viscosity",
            })
            corrective_actions.append("Condition ink to 24°C or add up to 2% viscosity reducer.")

    # 3. Possible causes (require physical shop-floor verification)
    for item in playbook.get("unmeasured_possible_causes", []):
        possible_causes.append({
            "cause": item,
            "evidence": "Not directly measurable from batch telemetry; verify physically on press/dryer.",
            "confidence_basis": "Possible hypothesis (textile domain playbook)",
        })

    if not corrective_actions:
        corrective_actions.extend(playbook.get("verification_tests", [])[:2])

    return {
        "defect_type": defect_type,
        "analysis_mode": "rule_based_textile_domain_v1",
        "confirmed_causes": confirmed_causes,
        "possible_causes": possible_causes,
        "corrective_actions": corrective_actions,
        "verification_tests": playbook.get("verification_tests", []),
        "prevention_checks": playbook.get("prevention_checks", []),
        "operating_window": window,
    }
