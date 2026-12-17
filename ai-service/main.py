import io
import json
from pathlib import Path
from typing import Any, Dict, Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from case_lifecycle import HistoricalCaseRepository
from history_matcher import (
    SimilarityThresholds,
    investigate_with_historical_reuse,
    match_historical_cases,
)
from root_cause import investigate_root_causes
from schemas import (
    CreateHistoricalCaseRequest,
    FeedbackRequest,
    HealthResponse,
    HistoricalMatchRequest,
    InvestigateRequest,
    InvestigateResponse,
    ProductionParameters,
)

MODEL_PATH = Path(__file__).resolve().parent / "models" / "mobilenetv3_printtrace.pth"
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MIN_IMAGE_DIM = 128

app = FastAPI(
    title="PrintTrace AI Inference & Investigation Service",
    description="FastAPI service for textile printing root-cause investigation, historical KNN intelligence, and MobileNetV3 inference.",
    version="2.0.0",
)

app.state.db_path = None

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_repository() -> HistoricalCaseRepository:
    override_path = getattr(app.state, "db_path", None)
    return HistoricalCaseRepository(db_path=Path(override_path) if override_path else None)


def _to_thresholds(cfg) -> Optional[SimilarityThresholds]:
    if cfg is None:
        return None
    return SimilarityThresholds(
        min_match_pct=cfg.min_match_pct,
        trusted_reuse_pct=cfg.trusted_reuse_pct,
        top_k=cfg.top_k,
    )


def _validate_uploaded_image(image_bytes: bytes) -> Dict[str, Any]:
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    try:
        with Image.open(io.BytesIO(image_bytes)) as pil_img:
            fmt = (pil_img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported image format '{fmt or 'unknown'}'. Supported formats: JPG, PNG, WEBP.",
                )
            width, height = pil_img.size
            pil_img.verify()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted image file: {exc}") from exc

    if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
        raise HTTPException(
            status_code=400,
            detail=f"Image resolution {width}x{height} is below minimum {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}.",
        )

    arr = np.frombuffer(image_bytes, np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        raise HTTPException(status_code=400, detail="OpenCV failed to decode uploaded image.")

    return {"format": fmt, "width": width, "height": height}


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    model_ready = MODEL_PATH.exists()
    return HealthResponse(
        status="ok",
        service="PrintTrace AI FastAPI Service",
        mobilenetv3_model_available=model_ready,
        model_path=str(MODEL_PATH),
        classification_status=(
            "ready"
            if model_ready
            else "unavailable (trained MobileNetV3 model weights do not exist yet)"
        ),
        root_cause_engine="rule_based_textile_domain_v1",
        historical_intelligence="knn_sqlite_lifecycle_v1",
    )


@app.post("/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    params: str = Form("{}"),
):
    """
    Validates image & production parameters, then checks for trained MobileNetV3 weights.
    Never fabricates ML predictions when trained weights do not exist.
    """
    image_bytes = await file.read()
    image_meta = _validate_uploaded_image(image_bytes)

    try:
        raw_params = json.loads(params) if params else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"Malformed JSON in 'params': {exc}") from exc

    if raw_params:
        try:
            ProductionParameters.model_validate(raw_params)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

    if not MODEL_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail={
                "error": "model_unavailable",
                "message": (
                    "Image defect classification is unavailable until a trained MobileNetV3 "
                    "model exists. Provide genuine labelled textile-printing images and train "
                    "train_mobilenetv3.py first."
                ),
                "model_expected_path": str(MODEL_PATH),
                "image_validated": image_meta,
            },
        )

    raise HTTPException(
        status_code=501,
        detail="Trained model loading is scheduled once Phase 5 MobileNetV3 training completes.",
    )


@app.post("/investigate", response_model=InvestigateResponse)
def investigate(payload: InvestigateRequest) -> InvestigateResponse:
    params_dict = payload.production_params.model_dump()
    if payload.include_historical_reuse:
        repo = get_repository()
        history = repo.list_historical_cases()
        bundle = investigate_with_historical_reuse(
            {"defect_type": payload.defect_type, **params_dict},
            history,
            thresholds=_to_thresholds(payload.thresholds),
        )
        fresh = bundle["fresh_investigation"]
        return InvestigateResponse(
            **fresh,
            historical_reuse={
                "reference_mode": bundle["reference_mode"],
                "reused_solution_reference": bundle["reused_solution_reference"],
                "safety_checks_executed": bundle["safety_checks_executed"],
                "recurring_count": bundle["historical_retrieval"]["recurring_count"],
                "recurring_alert": bundle["historical_retrieval"]["recurring_alert"],
                "causation_disclaimer": bundle["historical_retrieval"]["causation_disclaimer"],
            },
        )

    fresh = investigate_root_causes(payload.defect_type, params_dict)
    return InvestigateResponse(**fresh, historical_reuse=None)


@app.post("/historical/match")
def historical_match(payload: HistoricalMatchRequest):
    params_dict = payload.production_params.model_dump()
    if payload.historical_records is not None:
        records = payload.historical_records
    else:
        records = get_repository().list_historical_cases()

    return match_historical_cases(
        {"defect_type": payload.defect_type, **params_dict},
        records,
        thresholds=_to_thresholds(payload.thresholds),
    )


@app.post("/historical/cases", status_code=201)
def create_historical_case(payload: CreateHistoricalCaseRequest):
    repo = get_repository()
    params_dict = payload.production_params.model_dump()
    batch_code = params_dict.get("batch_code") or f"PT-{abs(hash(json.dumps(params_dict, sort_keys=True))) % 90000 + 10000}"

    try:
        case_id = repo.create_case({
            "case_code": payload.case_code or f"CASE-{batch_code}",
            "inspection_id": payload.inspection_id,
            "batch_code": batch_code,
            "defect_type": payload.defect_type,
            "defect_detected": payload.defect_detected,
            **params_dict,
        })
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create case: {exc}") from exc

    investigation = repo.investigate_and_recommend(
        case_id,
        thresholds=_to_thresholds(payload.thresholds),
    )
    if payload.action_taken:
        repo.record_action_taken(case_id, payload.action_taken)

    saved_case = repo.get_case(case_id)
    return {"case": saved_case, "investigation": investigation}


@app.post("/historical/feedback")
def submit_historical_feedback(payload: FeedbackRequest):
    repo = get_repository()
    existing = repo.get_case(payload.case_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Case id {payload.case_id} not found.")

    try:
        if payload.action_taken:
            repo.record_action_taken(payload.case_id, payload.action_taken)
        updated_case = repo.record_outcome_feedback(
            case_id=payload.case_id,
            outcome_status=payload.outcome_status,
            worked=payload.worked,
            engineer_name=payload.engineer_name,
            safety_checks_completed=payload.safety_checks_completed,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "case": updated_case,
        "feedback_analytics": repo.get_feedback_analytics(),
    }
