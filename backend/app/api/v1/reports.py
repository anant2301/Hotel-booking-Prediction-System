"""Downloadable PDF (ReportLab) and CSV (Pandas) reporting endpoints."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.api.v1.analytics import get_occupancy_forecast, get_revenue_analytics, get_risk_analysis
from app.core.deps import get_current_user, resolve_scoped_hotel_id
from app.database import get_db
from app.models.booking import Booking
from app.models.ml_ops import Prediction
from app.models.user import User
from app.services.audit_service import log_audit_event
from app.services.ml_service import load_historical_insights, load_model_metadata

router = APIRouter(prefix="/reports", tags=["Reports"])

REPORT_TYPES = {
    "booking_summaries",
    "cancellation_analysis",
    "risk_analysis",
    "occupancy",
    "revenue",
    "seasonal_demand",
    "prediction_results",
    "model_evaluation",
}


def _build_report_dataset(
    report_type: str,
    hotel_id: int | None,
    current_user: User,
    db: Session,
) -> tuple[str, str, list[dict[str, Any]]]:
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)

    if report_type == "booking_summaries":
        q = db.query(Booking).options(joinedload(Booking.hotel), joinedload(Booking.guest))
        if scoped_id is not None:
            q = q.filter(Booking.hotel_id == scoped_id)
        rows = [
            {
                "Reference": b.booking_reference,
                "Hotel": b.hotel.name if b.hotel else "",
                "Guest": b.guest.full_name if b.guest else "",
                "Arrival": b.arrival_date.isoformat(),
                "Departure": b.departure_date.isoformat(),
                "Status": b.status,
                "ADR": b.adr,
                "Est. Revenue": b.estimated_total_revenue,
                "Cancel Prob": round(b.cancellation_probability or 0.0, 3),
                "Risk": (b.risk_level or "low").upper(),
            }
            for b in q.order_by(Booking.arrival_date.desc()).limit(250).all()
        ]
        return "Booking Summaries Report", "Operational reservations and status summary.", rows

    if report_type == "cancellation_analysis":
        q = db.query(Booking).options(joinedload(Booking.hotel), joinedload(Booking.guest))
        if scoped_id is not None:
            q = q.filter(Booking.hotel_id == scoped_id)
        rows = [
            {
                "Reference": b.booking_reference,
                "Hotel": b.hotel.name if b.hotel else "",
                "Status": b.status,
                "Market Segment": b.market_segment,
                "Deposit Type": b.deposit_type,
                "Lead Time (d)": b.lead_time,
                "Cancel Prob (%)": round((b.cancellation_probability or 0.0) * 100.0, 1),
                "Risk Level": (b.risk_level or "low").upper(),
            }
            for b in q.order_by(Booking.cancellation_probability.desc().nullslast()).limit(250).all()
        ]
        return "Cancellation Analysis Report", "Bookings ranked by cancellation probability and commercial terms.", rows

    if report_type == "risk_analysis":
        data = get_risk_analysis(hotel_id=hotel_id, risk_level=None, arrival_from=None, arrival_to=None, current_user=current_user, db=db)
        rows = [
            {
                "Reference": b["booking_reference"],
                "Hotel": b["hotel_name"],
                "Guest": b["guest_name"],
                "Arrival": b["arrival_date"],
                "Deposit": b["deposit_type"],
                "Lead Days": b["lead_time"],
                "Cancel Prob (%)": round(b["cancellation_probability"] * 100.0, 1),
                "Risk": b["risk_level"].upper(),
                "Factors": ", ".join(b["risk_factors"]) or "Baseline",
            }
            for b in data["bookings"]
        ]
        return "Booking Risk Analysis Report", "Active and pending bookings segmented by cancellation risk.", rows

    if report_type == "occupancy":
        data = get_occupancy_forecast(hotel_id=hotel_id, horizon_days=30, current_user=current_user, db=db)
        rows = [
            {
                "Date": r["date"],
                "Series Type": r["type"].upper(),
                "Actual Occ (%)": r["actual_occupancy_pct"] if r["actual_occupancy_pct"] is not None else "-",
                "Booked (%)": r["booked_on_books_pct"],
                "Expected Occ (%)": r["expected_occupancy_pct"],
                "Expected Rooms": r["expected_rooms"],
                "Capacity": r["capacity"],
            }
            for r in data["daily_trend"]
        ]
        return "Occupancy Forecast Report", data["methodology_note"], rows

    if report_type == "revenue":
        data = get_revenue_analytics(hotel_id=hotel_id, current_user=current_user, db=db)
        rows = [
            {
                "Month": r["month"],
                "Historical Est. Revenue": r["historical_estimated"],
                "Gross Pipeline": r["gross_pipeline"],
                "Risk-Adjusted Forecast": r["expected_forecast"],
                "Average ADR": r["avg_adr"],
            }
            for r in data["monthly_trends"]
        ]
        return "Revenue Analytics Report", data["disclaimer"], rows

    if report_type == "seasonal_demand":
        insights = load_historical_insights()
        rows = [
            {
                "Month": r["arrival_date_month"],
                "Hotel": r["hotel"],
                "Historical Bookings": r["total_bookings"],
                "Cancel Rate (%)": round(r["cancellation_rate"] * 100.0, 1),
                "Avg ADR": r["avg_adr"],
                "Avg Lead Time": r["avg_lead_time"],
            }
            for r in insights["monthly_seasonality"]
        ]
        return "Seasonal Demand Report", "Historical demand patterns from hotel_bookings.csv.", rows

    if report_type == "prediction_results":
        preds = db.query(Prediction).order_by(Prediction.created_at.desc()).limit(250).all()
        rows = [
            {
                "ID": p.id,
                "Type": p.prediction_type,
                "Probability (%)": round(p.probability * 100.0, 1),
                "Outcome": p.predicted_outcome,
                "Risk Level": p.risk_level.upper(),
                "Batch ID": p.batch_id or "Single",
                "Created At": p.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for p in preds
        ]
        return "ML Prediction Results Report", "Recent single and batch cancellation/no-show scoring results.", rows

    if report_type == "model_evaluation":
        meta = load_model_metadata()
        rows = [
            {
                "Algorithm": c["algorithm"],
                "Accuracy": c["holdout_metrics"]["accuracy"],
                "ROC-AUC": c["holdout_metrics"]["roc_auc"],
                "PR-AUC": c["holdout_metrics"]["pr_auc"],
                "Precision": c["holdout_metrics"]["precision"],
                "Recall": c["holdout_metrics"]["recall"],
                "F1-Score": c["holdout_metrics"]["f1_score"],
                "Dedup Accuracy": c["dedup_holdout_metrics"]["accuracy"],
            }
            for c in meta["cancellation_model"]["all_candidates"]
        ]
        return (
            "ML Model Evaluation Report",
            "Chronological holdout metrics (Apr–Aug 2017) with all data leakage removed.",
            rows,
        )

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown report type.")


def _render_pdf(title: str, subtitle: str, rows: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>StaySense AI — {title}</b>", styles["Title"]),
        Paragraph(subtitle, styles["Normal"]),
        Paragraph(f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}", styles["Italic"]),
        Spacer(1, 12),
    ]

    if not rows:
        elements.append(Paragraph("No records matched the selected report filters.", styles["Normal"]))
    else:
        headers = list(rows[0].keys())
        table_data = [headers] + [[str(r.get(h, ""))[:38] for h in headers] for r in rows[:120]]
        table = Table(table_data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2F5E4E")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8F7F4")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)

    doc.build(elements)
    buf.seek(0)
    return buf.getvalue()


@router.get("/types")
def list_report_types():
    return {
        "reports": [
            {"key": "booking_summaries", "label": "Booking Summaries", "description": "Operational reservation roster, status, and risk summary"},
            {"key": "cancellation_analysis", "label": "Cancellation Analysis", "description": "Bookings ranked by cancellation risk and commercial policy"},
            {"key": "risk_analysis", "label": "Booking Risk Analysis", "description": "Active bookings segmented by Low, Medium, and High risk"},
            {"key": "occupancy", "label": "Occupancy Forecast", "description": "Actual vs ML risk-adjusted expected occupancy"},
            {"key": "revenue", "label": "Revenue Analytics", "description": "Estimated historical revenue, pipeline, and ADR analysis"},
            {"key": "seasonal_demand", "label": "Seasonal Demand", "description": "Historical seasonal patterns across months and hotels"},
            {"key": "prediction_results", "label": "Prediction Results", "description": "Recent single and batch prediction audit trail"},
            {"key": "model_evaluation", "label": "Model Evaluation", "description": "Leakage-free chronological holdout benchmarks"},
        ]
    }


@router.get("/{report_type}")
def export_report(
    report_type: str,
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    hotel_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unsupported report type '{report_type}'.")

    title, subtitle, rows = _build_report_dataset(report_type, hotel_id, current_user, db)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="export_report",
        entity_type="report",
        entity_id=report_type,
        details={"format": format, "hotel_id": hotel_id, "rows": len(rows)},
    )
    db.commit()

    if format == "csv":
        df = pd.DataFrame(rows) if rows else pd.DataFrame([{"message": "No records matched"}])
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="staysense_{report_type}.csv"'},
        )

    pdf_bytes = _render_pdf(title, subtitle, rows)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="staysense_{report_type}.pdf"'},
    )
