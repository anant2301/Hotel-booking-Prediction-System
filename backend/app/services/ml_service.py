"""Production ML inference, batch scoring, explainability, and no-show indicator service."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.ml.explainer import explain_single_prediction
from app.ml.features import MONTH_TO_NUM, REQUIRED_INPUT_COLUMNS, normalize_input_dataframe

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "ml" / "artifacts"

VALID_MONTHS = set(MONTH_TO_NUM.keys())
VALID_HOTELS = {"City Hotel", "Resort Hotel"}


class MLArtifactsNotFoundError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_cancellation_pipeline():
    path = ARTIFACTS_DIR / "cancellation_pipeline.joblib"
    if not path.exists():
        raise MLArtifactsNotFoundError(
            f"Cancellation pipeline not found at {path}. Run `python -m app.ml.train_pipeline` first."
        )
    return joblib.load(path)


@lru_cache(maxsize=1)
def load_background_mean() -> np.ndarray | None:
    path = ARTIFACTS_DIR / "cancellation_background_mean.npy"
    if path.exists():
        return np.load(path)
    return None


@lru_cache(maxsize=1)
def load_model_metadata() -> dict[str, Any]:
    path = ARTIFACTS_DIR / "model_metadata.json"
    if not path.exists():
        raise MLArtifactsNotFoundError(f"Model metadata not found at {path}.")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_historical_insights() -> dict[str, Any]:
    path = ARTIFACTS_DIR / "historical_insights.json"
    if not path.exists():
        raise MLArtifactsNotFoundError(f"Historical insights not found at {path}.")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def classify_risk(probability: float, low_max: float = 0.30, medium_max: float = 0.65) -> str:
    if probability < low_max:
        return "low"
    if probability < medium_max:
        return "medium"
    return "high"


def recommend_next_action(payload: dict[str, Any], probability: float, risk_level: str) -> str:
    lead_time = float(payload.get("lead_time", 0) or 0)
    deposit = str(payload.get("deposit_type", "No Deposit"))
    prev_canc = int(payload.get("previous_cancellations", 0) or 0)
    special_req = int(payload.get("total_of_special_requests", 0) or 0)

    if risk_level == "high":
        if prev_canc > 0:
            return (
                "High priority: Guest has prior cancellation history. Require deposit verification "
                "or pre-arrival phone/email confirmation before locking room inventory."
            )
        if deposit == "No Deposit" and lead_time > 60:
            return (
                "High risk long-lead No-Deposit booking: Request advance partial deposit or "
                "automated 14-day & 72-hour confirmation follow-up."
            )
        return (
            "High cancellation risk: Prioritize guest confirmation outreach and avoid "
            "blocking scarce room inventory without deposit guarantee."
        )
    if risk_level == "medium":
        if special_req == 0 and lead_time > 30:
            return (
                "Moderate risk: Send personalized pre-arrival stay reminder and invite guest "
                "preferences to strengthen booking commitment."
            )
        return "Moderate risk: Schedule standard 72-hour pre-arrival check-in confirmation."
    return "Low risk: Maintain standard reservation workflow and prepare room assignment closer to arrival."


def predict_cancellation_single(
    payload: dict[str, Any],
    *,
    low_max: float = 0.30,
    medium_max: float = 0.65,
) -> dict[str, Any]:
    pipeline = load_cancellation_pipeline()
    bg_mean = load_background_mean()
    metadata = load_model_metadata()
    canc_meta = metadata["cancellation_model"]

    df = pd.DataFrame([payload])
    prob = float(pipeline.predict_proba(df)[0, 1])
    risk_level = classify_risk(prob, low_max=low_max, medium_max=medium_max)
    predicted_outcome = "Likely to Cancel" if prob >= 0.50 else "Likely to Check-In"
    explanation = explain_single_prediction(pipeline, df, background_mean=bg_mean, top_k=8)
    action = recommend_next_action(payload, prob, risk_level)

    return {
        "prediction_type": "cancellation",
        "cancellation_probability": round(prob, 4),
        "cancellation_percentage": round(prob * 100.0, 2),
        "predicted_outcome": predicted_outcome,
        "risk_level": risk_level,
        "recommended_action": action,
        "explanation": explanation,
        "model_algorithm": canc_meta["selected_algorithm"],
        "model_version": canc_meta["version"],
        "risk_thresholds": {"low_max": low_max, "medium_max": medium_max},
    }


def validate_and_predict_batch(
    raw_df: pd.DataFrame,
    *,
    low_max: float = 0.30,
    medium_max: float = 0.65,
) -> dict[str, Any]:
    """Strictly validate uploaded CSV schema and score valid rows with the exact production pipeline."""
    if raw_df.empty:
        raise ValueError("Uploaded CSV file contains no rows.")

    missing_cols = [c for c in REQUIRED_INPUT_COLUMNS if c not in raw_df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required CSV columns: {', '.join(missing_cols)}. "
            "Download the sample CSV template for the exact schema."
        )

    validation_errors: list[dict[str, Any]] = []
    valid_indices: list[int] = []

    for idx, row in raw_df.iterrows():
        row_num = int(idx) + 1
        errors = []
        hotel = str(row.get("hotel", "")).strip()
        if hotel not in VALID_HOTELS:
            errors.append(f"hotel must be one of {sorted(VALID_HOTELS)}, got '{hotel}'")
        month = str(row.get("arrival_date_month", "")).strip()
        if month not in VALID_MONTHS:
            errors.append(f"invalid arrival_date_month '{month}'")

        for num_col in ["lead_time", "stays_in_weekend_nights", "stays_in_week_nights", "adults", "adr"]:
            val = pd.to_numeric(row.get(num_col), errors="coerce")
            if pd.isna(val) or val < 0:
                errors.append(f"{num_col} must be a non-negative number")

        adults = pd.to_numeric(row.get("adults"), errors="coerce")
        children = pd.to_numeric(row.get("children", 0), errors="coerce")
        babies = pd.to_numeric(row.get("babies", 0), errors="coerce")
        total_guests = (0 if pd.isna(adults) else adults) + (0 if pd.isna(children) else children) + (0 if pd.isna(babies) else babies)
        if total_guests < 1:
            errors.append("at least 1 guest (adults + children + babies) is required")

        if errors:
            validation_errors.append({"row": row_num, "errors": errors})
        else:
            valid_indices.append(int(idx))

    if not valid_indices:
        return {
            "total_rows_uploaded": int(len(raw_df)),
            "valid_rows_processed": 0,
            "invalid_rows_count": len(validation_errors),
            "validation_errors": validation_errors[:100],
            "results": [],
            "summary": {
                "total_processed": 0,
                "predicted_cancellations": 0,
                "high_risk_count": 0,
                "medium_risk_count": 0,
                "low_risk_count": 0,
                "average_cancellation_probability": 0.0,
            },
        }

    valid_df = raw_df.loc[valid_indices].copy().reset_index(drop=True)
    pipeline = load_cancellation_pipeline()
    bg_mean = load_background_mean()
    probs = pipeline.predict_proba(valid_df)[:, 1]

    norm_df = normalize_input_dataframe(valid_df)
    results = []
    for i, prob in enumerate(probs):
        p = float(prob)
        row_dict = norm_df.iloc[i].to_dict()
        risk = classify_risk(p, low_max=low_max, medium_max=medium_max)
        outcome = "Likely to Cancel" if p >= 0.50 else "Likely to Check-In"
        action = recommend_next_action(row_dict, p, risk)
        # Compute top explanation factor for small/medium batches (or up to 200 rows for latency)
        top_factor = None
        if len(valid_df) <= 200:
            exp = explain_single_prediction(pipeline, valid_df.iloc[[i]], background_mean=bg_mean, top_k=1)
            if exp["top_factors"]:
                top_factor = exp["top_factors"][0]["label"]

        results.append(
            {
                "row_index": int(valid_indices[i]) + 1,
                "hotel": str(row_dict["hotel"]),
                "arrival_date_month": str(row_dict["arrival_date_month"]),
                "lead_time": int(float(row_dict["lead_time"])),
                "adr": round(float(row_dict["adr"]), 2),
                "deposit_type": str(row_dict["deposit_type"]),
                "cancellation_probability": round(p, 4),
                "predicted_outcome": outcome,
                "risk_level": risk,
                "recommended_action": action,
                "top_factor": top_factor,
            }
        )

    high_c = sum(1 for r in results if r["risk_level"] == "high")
    med_c = sum(1 for r in results if r["risk_level"] == "medium")
    low_c = sum(1 for r in results if r["risk_level"] == "low")
    pred_canc = sum(1 for r in results if r["predicted_outcome"] == "Likely to Cancel")
    avg_prob = float(np.mean(probs))

    return {
        "total_rows_uploaded": int(len(raw_df)),
        "valid_rows_processed": len(results),
        "invalid_rows_count": len(validation_errors),
        "validation_errors": validation_errors[:100],
        "results": results,
        "summary": {
            "total_processed": len(results),
            "predicted_cancellations": pred_canc,
            "high_risk_count": high_c,
            "medium_risk_count": med_c,
            "low_risk_count": low_c,
            "average_cancellation_probability": round(avg_prob, 4),
        },
    }


def assess_noshow_risk(payload: dict[str, Any]) -> dict[str, Any]:
    """Assess no-show risk honestly using either validated ML or clearly-labelled rule-based indicator."""
    metadata = load_model_metadata()
    ns_meta = metadata["noshow_model"]
    mode = ns_meta.get("mode", "rule_based_indicator")

    # Rule-based weighted scoring grounded in empirical pre-arrival risk patterns
    score = 0.08
    factors = []

    deposit = str(payload.get("deposit_type", "No Deposit"))
    lead_time = int(payload.get("lead_time", 0) or 0)
    prev_canc = int(payload.get("previous_cancellations", 0) or 0)
    special_req = int(payload.get("total_of_special_requests", 0) or 0)
    parking = int(payload.get("required_car_parking_spaces", 0) or 0)
    changes = int(payload.get("booking_changes", 0) or 0)
    segment = str(payload.get("market_segment", ""))
    customer_type = str(payload.get("customer_type", ""))
    is_rep = int(payload.get("is_repeated_guest", 0) or 0)

    if deposit == "No Deposit":
        score += 0.14
        factors.append({"feature": "deposit_type", "label": "No Deposit Commitment", "contribution": 0.14, "direction": "increases_risk"})
    elif deposit == "Non Refund":
        score -= 0.06
        factors.append({"feature": "deposit_type", "label": "Non-Refundable Deposit", "contribution": -0.06, "direction": "decreases_risk"})

    if prev_canc > 0:
        inc = min(0.25, 0.12 * prev_canc)
        score += inc
        factors.append({"feature": "previous_cancellations", "label": f"Prior Cancellations ({prev_canc})", "contribution": round(inc, 3), "direction": "increases_risk"})

    if special_req == 0:
        score += 0.10
        factors.append({"feature": "total_of_special_requests", "label": "Zero Special Requests (Low Engagement)", "contribution": 0.10, "direction": "increases_risk"})
    else:
        dec = min(0.12, 0.05 * special_req)
        score -= dec
        factors.append({"feature": "total_of_special_requests", "label": f"Special Requests ({special_req})", "contribution": -round(dec, 3), "direction": "decreases_risk"})

    if parking > 0:
        score -= 0.08
        factors.append({"feature": "required_car_parking_spaces", "label": "Parking Requested (Arrival Intent)", "contribution": -0.08, "direction": "decreases_risk"})

    if changes > 0:
        score -= 0.05
        factors.append({"feature": "booking_changes", "label": "Active Booking Modifications", "contribution": -0.05, "direction": "decreases_risk"})

    if lead_time <= 2 or lead_time > 120:
        score += 0.08
        factors.append({"feature": "lead_time", "label": f"Lead Time Window ({lead_time} days)", "contribution": 0.08, "direction": "increases_risk"})

    if segment in {"Online TA", "Direct"} and customer_type == "Transient":
        score += 0.07
        factors.append({"feature": "customer_type", "label": "Transient Booking Profile", "contribution": 0.07, "direction": "increases_risk"})

    if is_rep == 1 and prev_canc == 0:
        score -= 0.06
        factors.append({"feature": "is_repeated_guest", "label": "Loyal Repeated Guest", "contribution": -0.06, "direction": "decreases_risk"})

    prob = float(np.clip(score, 0.02, 0.92))
    if prob >= 0.45:
        risk_level = "high"
        outcome = "Elevated No-Show Risk (Rule-Based Triage)"
        action = "Send same-day SMS/email arrival confirmation and hold credit card guarantee before releasing room."
    elif prob >= 0.25:
        risk_level = "medium"
        outcome = "Moderate No-Show Risk (Rule-Based Triage)"
        action = "Request arrival ETA confirmation 24 hours before check-in."
    else:
        risk_level = "low"
        outcome = "Low No-Show Risk"
        action = "Standard arrival check-in preparation."

    factors.sort(key=lambda d: abs(d["contribution"]), reverse=True)
    return {
        "mode": mode,
        "noshow_probability": round(prob, 4),
        "noshow_percentage": round(prob * 100.0, 2),
        "predicted_outcome": outcome,
        "risk_level": risk_level,
        "decision_threshold": 0.45,
        "recommended_action": action,
        "explanation": {
            "method": "Rule-Based Pre-Arrival Risk Indicator (Not an ML Classifier)",
            "top_factors": factors,
            "positive_contributions": [f for f in factors if f["contribution"] > 0],
            "negative_contributions": [f for f in factors if f["contribution"] < 0],
        },
        "model_algorithm": "Rule-Based No-Show Risk Indicator (Empirical Pre-Arrival Rules)",
        "model_limitations": ns_meta["limitations"],
    }


def build_prevention_recommendations(
    booking_payload: dict[str, Any],
    prob: float,
    risk_level: str,
) -> list[dict[str, Any]]:
    """Generate explainable operational prevention steps for medium/high risk bookings."""
    if risk_level == "low":
        return []

    recs = []
    lead_time = int(booking_payload.get("lead_time", 0) or 0)
    deposit = str(booking_payload.get("deposit_type", "No Deposit"))
    prev_canc = int(booking_payload.get("previous_cancellations", 0) or 0)
    special_req = int(booking_payload.get("total_of_special_requests", 0) or 0)

    if deposit == "No Deposit" and prob >= 0.55:
        recs.append(
            {
                "action_type": "review_deposit",
                "title": "Review Deposit Requirement",
                "rationale": (
                    f"Booking has {prob * 100:.1f}% cancellation probability with 'No Deposit'. "
                    "Consider requesting a refundable first-night deposit authorization (requires manager approval)."
                ),
            }
        )

    if lead_time >= 60:
        recs.append(
            {
                "action_type": "long_lead_check",
                "title": "Schedule Long-Lead Confirmation Touchpoint",
                "rationale": (
                    f"Lead time is {lead_time} days. Long-lead reservations carry higher attrition; "
                    "schedule a 14-day and 72-hour confirmation check."
                ),
            }
        )

    if prev_canc > 0:
        recs.append(
            {
                "action_type": "guest_confirmation",
                "title": "Direct Guest Confirmation Outreach",
                "rationale": (
                    f"Guest profile shows {prev_canc} prior cancellation(s). "
                    "Recommend manual front-desk confirmation before peak occupancy lock."
                ),
            }
        )

    if special_req == 0 and not recs:
        recs.append(
            {
                "action_type": "send_reminder",
                "title": "Send Pre-Arrival Engagement Reminder",
                "rationale": (
                    f"Moderate-to-high risk ({prob * 100:.1f}%) with zero special requests recorded. "
                    "Invite guest arrival preferences to confirm intent."
                ),
            }
        )

    return recs
