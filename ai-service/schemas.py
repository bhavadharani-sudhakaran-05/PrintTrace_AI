"""
Pydantic v2 Request & Response Schemas for PrintTrace AI FastAPI Service.
Validates production parameters, defect categories, thresholds, and feedback payloads.
"""

import math
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

DefectCategory = Literal[
    "Cracking",
    "Bleeding",
    "Fading",
    "Pinholes",
    "Uneven Coverage",
    "Normal",
    "No Defect",
    "Uncertain",
    "cracking",
    "bleeding",
    "fading",
    "pinholes",
    "uneven_coverage",
    "normal",
    "uncertain",
]

OutcomeStatus = Literal["resolved", "partially_resolved", "unresolved"]


class ProductionParameters(BaseModel):
    batch_code: Optional[str] = Field(default=None, max_length=64)
    operator_name: Optional[str] = Field(default="Quality Engineer", max_length=120)
    ink_type: str = Field(..., min_length=2, max_length=80)
    ink_viscosity: Optional[str] = Field(default="Medium (450 cP)", max_length=60)
    fabric_type: str = Field(..., min_length=2, max_length=80)
    fabric_gsm: Optional[float] = Field(default=180.0, ge=30.0, le=1200.0)
    temperature_c: Optional[float] = Field(default=None, ge=15.0, le=320.0)
    curing_time_sec: Optional[float] = Field(default=None, ge=1.0, le=1200.0)
    printing_pressure_bar: Optional[float] = Field(default=None, ge=0.1, le=10.0)
    mesh_count: Optional[float] = Field(default=120.0, ge=20.0, le=400.0)
    ambient_humidity_pct: Optional[float] = Field(default=55.0, ge=5.0, le=100.0)
    print_speed_m_min: Optional[float] = Field(default=12.0, ge=0.5, le=60.0)

    @field_validator(
        "fabric_gsm",
        "temperature_c",
        "curing_time_sec",
        "printing_pressure_bar",
        "mesh_count",
        "ambient_humidity_pct",
        "print_speed_m_min",
    )
    @classmethod
    def check_finite(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and (math.isnan(v) or math.isinf(v)):
            raise ValueError("Numeric parameter must be finite")
        return v


class ThresholdConfig(BaseModel):
    min_match_pct: float = Field(default=60.0, ge=0.0, le=100.0)
    trusted_reuse_pct: float = Field(default=82.0, ge=0.0, le=100.0)
    top_k: int = Field(default=5, ge=1, le=25)


class InvestigateRequest(BaseModel):
    defect_type: DefectCategory
    production_params: ProductionParameters
    include_historical_reuse: bool = True
    thresholds: Optional[ThresholdConfig] = None


class HistoricalMatchRequest(BaseModel):
    defect_type: DefectCategory
    production_params: ProductionParameters
    thresholds: Optional[ThresholdConfig] = None
    historical_records: Optional[List[Dict[str, Any]]] = None


class CreateHistoricalCaseRequest(BaseModel):
    case_code: Optional[str] = Field(default=None, max_length=64)
    inspection_id: Optional[int] = Field(default=None, ge=1)
    defect_type: DefectCategory
    defect_detected: bool = True
    production_params: ProductionParameters
    action_taken: Optional[str] = Field(default=None, max_length=500)
    thresholds: Optional[ThresholdConfig] = None


class FeedbackRequest(BaseModel):
    case_id: int = Field(..., ge=1)
    action_taken: Optional[str] = Field(default=None, max_length=500)
    outcome_status: OutcomeStatus
    worked: bool
    engineer_name: str = Field(..., min_length=2, max_length=120)
    safety_checks_completed: bool = True
    notes: str = Field(default="", max_length=1000)


class HealthResponse(BaseModel):
    status: str
    service: str
    cv_engine_ready: bool
    ml_required: bool
    analysis_mode: str
    classification_status: str
    root_cause_engine: str
    historical_intelligence: str


class BBoxSchema(BaseModel):
    x: float
    y: float
    w: float
    h: float


class AnalyzeResponse(BaseModel):
    defectDetected: bool
    defectType: str
    confidencePct: float
    severity: str
    bbox: BBoxSchema
    secondaryDefects: List[Dict[str, Any]] = []
    cvMetrics: Dict[str, Any]
    engine: str
    imageMetadata: Dict[str, Any]


class InvestigateResponse(BaseModel):
    defect_type: str
    analysis_mode: str
    threshold_basis: str
    confirmed_causes: List[Dict[str, Any]]
    possible_causes: List[Dict[str, Any]]
    corrective_actions: List[str]
    verification_tests: List[str]
    prevention_checks: List[str]
    invalid_or_missing_parameters: List[Dict[str, Any]]
    operating_window: Dict[str, Any]
    historical_reuse: Optional[Dict[str, Any]] = None
