"""ML prediction, batch CSV scoring, explainability, and no-show assessment routes."""

from __future__ import annotations

import io
import uuid
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import (
    ROLE_DATA_ANALYST,
    ROLE_HOTEL_MANAGER,
    ROLE_HOTEL_STAFF,
    ROLE_SUPER_ADMIN,
    enforce_hotel_scope,
    get_current_user,
    require_roles,
)
from app.database import get_db
from app.ml.features import REQUIRED_INPUT_COLUMNS
from app.models.booking import Booking
from app.models.ml_ops import ModelVersion, Prediction
from app.models.user import User
from app.schemas.prediction import (
    BatchPredictionResponse,
    NoShowPredictionResponse,
    PredictionInput,
    PredictionResponse,
)
from app.services.audit_service import log_audit_event
from app.services.ml_service import (
    assess_noshow_risk,
    predict_cancellation_single,
    validate_and_predict_batch,
)
from app.services.settings_service import get_risk_thresholds

router = APIRouter(prefix="/predictions", tags=["ML Predictions"])


@router.post("/cancellation", response_model=PredictionResponse)
def predict_single(
    payload: PredictionInput,
    current_user: User = Depends(
        require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF, ROLE_DATA_ANALYST)
    ),
    db: Session = Depends(get_db),
):
    thresholds = get_risk_thresholds(db)
    raw = payload.model_dump(exclude={"booking_id"})
    result = predict_cancellation_single(
        raw,
        low_max=thresholds["low_max"],
        medium_max=thresholds["medium_max"],
    )

    if payload.booking_id is not None:
        booking = db.query(Booking).filter(Booking.id == payload.booking_id).first()
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced booking not found.")
        enforce_hotel_scope(current_user, booking.hotel_id)
        booking.cancellation_probability = result["cancellation_probability"]
        booking.risk_level = result["risk_level"]

    mv = (
        db.query(ModelVersion)
        .filter(ModelVersion.target_name == "is_canceled", ModelVersion.is_active.is_(True))
        .first()
    )
    pred = Prediction(
        booking_id=payload.booking_id,
        model_version_id=mv.id if mv else None,
        prediction_type="cancellation",
        probability=result["cancellation_probability"],
        predicted_outcome=result["predicted_outcome"],
        risk_level=result["risk_level"],
        input_payload=raw,
        explanation=result["explanation"],
        recommended_action=result["recommended_action"],
        created_by_id=current_user.id,
    )
    db.add(pred)
    db.flush()
    log_audit_event(
        db,
        user_id=current_user.id,
        action="single_prediction",
        entity_type="prediction",
        entity_id=pred.id,
        details={"probability": result["cancellation_probability"], "risk_level": result["risk_level"]},
    )
    db.commit()
    db.refresh(pred)
    result["id"] = pred.id
    result["created_at"] = pred.created_at
    return PredictionResponse(**result)


@router.post("/noshow", response_model=NoShowPredictionResponse)
def predict_noshow(
    payload: PredictionInput,
    current_user: User = Depends(
        require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF, ROLE_DATA_ANALYST)
    ),
    db: Session = Depends(get_db),
):
    raw = payload.model_dump(exclude={"booking_id"})
    res = assess_noshow_risk(raw)

    pred = Prediction(
        booking_id=payload.booking_id,
        prediction_type="no_show",
        probability=res["noshow_probability"],
        predicted_outcome=res["predicted_outcome"],
        risk_level=res["risk_level"],
        input_payload=raw,
        explanation=res["explanation"],
        recommended_action=res["recommended_action"],
        created_by_id=current_user.id,
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)
    res["id"] = pred.id
    return NoShowPredictionResponse(**res)


@router.post("/batch", response_model=BatchPredictionResponse)
async def predict_batch_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(
        require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_DATA_ANALYST)
    ),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are accepted for batch prediction.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded CSV file is empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="CSV file exceeds 10 MB limit.")

    try:
        raw_df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse CSV file: {exc}",
        )

    thresholds = get_risk_thresholds(db)
    try:
        batch_out = validate_and_predict_batch(
            raw_df,
            low_max=thresholds["low_max"],
            medium_max=thresholds["medium_max"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    batch_id = f"batch_{uuid.uuid4().hex[:12]}"
    mv = (
        db.query(ModelVersion)
        .filter(ModelVersion.target_name == "is_canceled", ModelVersion.is_active.is_(True))
        .first()
    )

    for r in batch_out["results"]:
        db.add(
            Prediction(
                model_version_id=mv.id if mv else None,
                prediction_type="cancellation",
                probability=r["cancellation_probability"],
                predicted_outcome=r["predicted_outcome"],
                risk_level=r["risk_level"],
                input_payload=r,
                explanation={"method": "Batch Pipeline", "top_factor": r.get("top_factor")},
                recommended_action=r["recommended_action"],
                batch_id=batch_id,
                created_by_id=current_user.id,
            )
        )

    log_audit_event(
        db,
        user_id=current_user.id,
        action="batch_prediction",
        entity_type="prediction_batch",
        entity_id=batch_id,
        details={
            "filename": file.filename,
            "total_rows": batch_out["total_rows_uploaded"],
            "valid_rows": batch_out["valid_rows_processed"],
            "invalid_rows": batch_out["invalid_rows_count"],
        },
    )
    db.commit()

    return BatchPredictionResponse(
        batch_id=batch_id,
        csv_download_token=batch_id,
        **batch_out,
    )


@router.get("/batch/{batch_id}/download")
def download_batch_csv(
    batch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Prediction)
        .filter(Prediction.batch_id == batch_id)
        .order_by(Prediction.id.asc())
        .all()
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch prediction results not found.")

    records = []
    for r in rows:
        payload = r.input_payload or {}
        records.append(
            {
                "row_index": payload.get("row_index"),
                "hotel": payload.get("hotel"),
                "arrival_date_month": payload.get("arrival_date_month"),
                "lead_time": payload.get("lead_time"),
                "adr": payload.get("adr"),
                "deposit_type": payload.get("deposit_type"),
                "cancellation_probability": r.probability,
                "predicted_outcome": r.predicted_outcome,
                "risk_level": r.risk_level,
                "top_factor": payload.get("top_factor"),
                "recommended_action": r.recommended_action,
            }
        )

    buf = io.StringIO()
    pd.DataFrame(records).to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{batch_id}_predictions.csv"'},
    )


@router.get("/template")
def download_csv_template():
    """Return a valid sample CSV template matching the exact batch prediction schema."""
    sample_rows = [
        {
            "hotel": "City Hotel",
            "lead_time": 95,
            "arrival_date_month": "August",
            "arrival_date_week_number": 33,
            "arrival_date_day_of_month": 14,
            "stays_in_weekend_nights": 1,
            "stays_in_week_nights": 3,
            "adults": 2,
            "children": 0,
            "babies": 0,
            "meal": "BB",
            "country": "PRT",
            "market_segment": "Online TA",
            "distribution_channel": "TA/TO",
            "is_repeated_guest": 0,
            "previous_cancellations": 0,
            "previous_bookings_not_canceled": 0,
            "reserved_room_type": "A",
            "deposit_type": "No Deposit",
            "customer_type": "Transient",
            "adr": 125.0,
            "required_car_parking_spaces": 0,
            "total_of_special_requests": 1,
        },
        {
            "hotel": "Resort Hotel",
            "lead_time": 12,
            "arrival_date_month": "October",
            "arrival_date_week_number": 41,
            "arrival_date_day_of_month": 10,
            "stays_in_weekend_nights": 2,
            "stays_in_week_nights": 2,
            "adults": 2,
            "children": 1,
            "babies": 0,
            "meal": "HB",
            "country": "GBR",
            "market_segment": "Direct",
            "distribution_channel": "Direct",
            "is_repeated_guest": 1,
            "previous_cancellations": 0,
            "previous_bookings_not_canceled": 2,
            "reserved_room_type": "D",
            "deposit_type": "No Deposit",
            "customer_type": "Transient",
            "adr": 148.5,
            "required_car_parking_spaces": 1,
            "total_of_special_requests": 2,
        },
    ]
    buf = io.StringIO()
    pd.DataFrame(sample_rows).to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sample_bookings_template.csv"'},
    )


@router.get("/history")
def list_prediction_history(
    prediction_type: str | None = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Prediction)
    if prediction_type:
        q = q.filter(Prediction.prediction_type == prediction_type)
    rows = q.order_by(Prediction.created_at.desc(), Prediction.id.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": r.id,
            "booking_id": r.booking_id,
            "prediction_type": r.prediction_type,
            "probability": r.probability,
            "predicted_outcome": r.predicted_outcome,
            "risk_level": r.risk_level,
            "recommended_action": r.recommended_action,
            "batch_id": r.batch_id,
            "explanation": r.explanation,
            "input_payload": r.input_payload,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/required-columns")
def get_required_columns():
    return {"required_columns": REQUIRED_INPUT_COLUMNS}


@router.get("/{prediction_id}")
def get_prediction_detail(
    prediction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pred = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if pred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction record not found.")
    if pred.booking_id:
        booking = db.query(Booking).filter(Booking.id == pred.booking_id).first()
        if booking:
            enforce_hotel_scope(current_user, booking.hotel_id)
    return {
        "id": pred.id,
        "booking_id": pred.booking_id,
        "prediction_type": pred.prediction_type,
        "probability": pred.probability,
        "cancellation_percentage": round(pred.probability * 100.0, 2),
        "predicted_outcome": pred.predicted_outcome,
        "risk_level": pred.risk_level,
        "input_payload": pred.input_payload,
        "explanation": pred.explanation,
        "recommended_action": pred.recommended_action,
        "batch_id": pred.batch_id,
        "created_at": pred.created_at,
    }
