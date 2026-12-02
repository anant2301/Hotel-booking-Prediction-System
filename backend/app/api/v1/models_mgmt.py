"""Model evaluation, configurable risk thresholds, and audit log endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import (
    ROLE_DATA_ANALYST,
    ROLE_SUPER_ADMIN,
    get_current_user,
    require_roles,
)
from app.database import get_db
from app.models.ml_ops import AuditLog, ModelVersion
from app.models.user import User
from app.schemas.prediction import RiskThresholdsUpdate
from app.services.audit_service import log_audit_event
from app.services.ml_service import load_model_metadata
from app.services.settings_service import get_risk_thresholds, set_risk_thresholds

router = APIRouter(tags=["Models & Settings"])


@router.get("/models/evaluation")
def get_model_evaluation(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    metadata = load_model_metadata()
    thresholds = get_risk_thresholds(db)
    versions = db.query(ModelVersion).order_by(ModelVersion.trained_at.desc()).all()
    return {
        "metadata": metadata,
        "active_risk_thresholds": thresholds,
        "registered_versions": [
            {
                "id": v.id,
                "model_name": v.model_name,
                "target_name": v.target_name,
                "algorithm": v.algorithm,
                "version": v.version,
                "is_active": v.is_active,
                "trained_at": v.trained_at,
            }
            for v in versions
        ],
    }


@router.get("/models/risk-thresholds")
def fetch_risk_thresholds(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_risk_thresholds(db)


@router.patch("/models/risk-thresholds")
def update_risk_thresholds(
    payload: RiskThresholdsUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_DATA_ANALYST)),
    db: Session = Depends(get_db),
):
    updated = set_risk_thresholds(db, low_max=payload.low_max, medium_max=payload.medium_max)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="update_risk_thresholds",
        entity_type="system_setting",
        entity_id="risk_thresholds",
        details=updated,
    )
    db.commit()
    return updated


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at,
        }
        for l in logs
    ]
