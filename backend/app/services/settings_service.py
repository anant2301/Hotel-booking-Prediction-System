"""System settings helper (e.g. configurable risk thresholds)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.ml_ops import SystemSetting


def get_risk_thresholds(db: Session) -> dict[str, float]:
    """Return configurable cancellation risk thresholds from DB or defaults."""
    setting = db.query(SystemSetting).filter(SystemSetting.key == "risk_thresholds").first()
    if setting and isinstance(setting.value, dict):
        low_max = float(setting.value.get("low_max", 0.30))
        medium_max = float(setting.value.get("medium_max", 0.65))
        return {"low_max": low_max, "medium_max": medium_max}
    cfg = get_settings()
    return {"low_max": cfg.RISK_LOW_MAX, "medium_max": cfg.RISK_MEDIUM_MAX}


def set_risk_thresholds(db: Session, *, low_max: float, medium_max: float) -> dict[str, float]:
    setting = db.query(SystemSetting).filter(SystemSetting.key == "risk_thresholds").first()
    val = {"low_max": round(low_max, 4), "medium_max": round(medium_max, 4)}
    if setting is None:
        setting = SystemSetting(
            key="risk_thresholds",
            value=val,
            description="Configurable probability thresholds for Low, Medium, and High cancellation risk.",
        )
        db.add(setting)
    else:
        setting.value = val
    db.commit()
    return val
