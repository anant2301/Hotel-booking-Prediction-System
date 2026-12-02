"""Business Intelligence, Risk Analysis, Forecasting, and Prevention routes."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.deps import (
    ROLE_HOTEL_MANAGER,
    ROLE_HOTEL_STAFF,
    ROLE_SUPER_ADMIN,
    enforce_hotel_scope,
    get_current_user,
    require_roles,
    resolve_scoped_hotel_id,
)
from app.database import get_db
from app.models.booking import Booking
from app.models.hotel import Hotel, Room
from app.models.ml_ops import Alert, PreventionRecommendation
from app.models.user import User
from app.schemas.prediction import PreventionRecommendationOut, PreventionStatusUpdate
from app.services.audit_service import log_audit_event
from app.services.ml_service import load_historical_insights

router = APIRouter(prefix="/analytics", tags=["Analytics & BI"])


def _scoped_bookings_query(db: Session, scoped_hotel_id: int | None):
    q = db.query(Booking)
    if scoped_hotel_id is not None:
        q = q.filter(Booking.hotel_id == scoped_hotel_id)
    return q


def _hotel_capacity(db: Session, hotel_id: int | None) -> int:
    rq = db.query(func.count(Room.id)).filter(Room.maintenance_status == "operational")
    if hotel_id is not None:
        rq = rq.filter(Room.hotel_id == hotel_id)
    room_cnt = int(rq.scalar() or 0)
    if room_cnt > 0:
        return room_cnt
    hq = db.query(func.coalesce(func.sum(Hotel.total_room_capacity), 0)).filter(Hotel.operational_status == "active")
    if hotel_id is not None:
        hq = hq.filter(Hotel.id == hotel_id)
    return max(int(hq.scalar() or 0), 1)


@router.get("/dashboard")
def get_admin_dashboard(
    hotel_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    today = date.today()
    bookings = (
        _scoped_bookings_query(db, scoped_id)
        .options(joinedload(Booking.hotel), joinedload(Booking.guest))
        .all()
    )

    total_bookings = len(bookings)
    confirmed_bookings = sum(1 for b in bookings if b.status in {"confirmed", "checked_in", "completed"})
    cancelled_bookings = sum(1 for b in bookings if b.status == "cancelled")
    noshow_bookings = sum(1 for b in bookings if b.status == "no_show")
    high_risk_bookings = sum(
        1 for b in bookings if b.risk_level == "high" and b.status in {"pending", "confirmed"}
    )

    cancellation_rate = round((cancelled_bookings / total_bookings) * 100.0, 2) if total_bookings else 0.0
    noshow_rate = round((noshow_bookings / total_bookings) * 100.0, 2) if total_bookings else 0.0

    non_cancelled = [b for b in bookings if b.status not in {"cancelled", "no_show"}]
    estimated_revenue = round(sum(b.estimated_total_revenue for b in non_cancelled), 2)
    avg_adr = round(sum(b.adr for b in non_cancelled) / len(non_cancelled), 2) if non_cancelled else 0.0

    capacity = _hotel_capacity(db, scoped_id)
    occupied_today = sum(
        1
        for b in bookings
        if b.status in {"confirmed", "checked_in"} and b.arrival_date <= today < b.departure_date
    )
    occupancy_rate = round(min(100.0, (occupied_today / capacity) * 100.0), 2)

    upcoming_arrivals = [
        {
            "id": b.id,
            "booking_reference": b.booking_reference,
            "guest_name": b.guest.full_name if b.guest else "Guest",
            "hotel_name": b.hotel.name if b.hotel else "",
            "arrival_date": b.arrival_date.isoformat(),
            "departure_date": b.departure_date.isoformat(),
            "status": b.status,
            "risk_level": b.risk_level or "low",
            "cancellation_probability": b.cancellation_probability or 0.0,
            "adr": b.adr,
        }
        for b in sorted(bookings, key=lambda x: x.arrival_date)
        if b.status in {"pending", "confirmed"} and today <= b.arrival_date <= today + timedelta(days=7)
    ][:10]

    # Monthly booking trends from operational DB
    trend_map: dict[str, dict] = defaultdict(lambda: {"month": "", "total": 0, "confirmed": 0, "cancelled": 0, "estimated_revenue": 0.0})
    for b in bookings:
        key = b.arrival_date.strftime("%Y-%m")
        trend_map[key]["month"] = key
        trend_map[key]["total"] += 1
        if b.status in {"confirmed", "checked_in", "completed"}:
            trend_map[key]["confirmed"] += 1
        if b.status == "cancelled":
            trend_map[key]["cancelled"] += 1
        if b.status not in {"cancelled", "no_show"}:
            trend_map[key]["estimated_revenue"] = round(trend_map[key]["estimated_revenue"] + b.estimated_total_revenue, 2)
    booking_trends = [trend_map[k] for k in sorted(trend_map.keys())]

    # Hotel-wise comparisons
    hq = db.query(Hotel)
    if scoped_id is not None:
        hq = hq.filter(Hotel.id == scoped_id)
    hotels = hq.all()
    hotel_comparisons = []
    for h in hotels:
        hb = [b for b in bookings if b.hotel_id == h.id]
        h_cap = _hotel_capacity(db, h.id)
        h_occ = sum(1 for b in hb if b.status in {"confirmed", "checked_in"} and b.arrival_date <= today < b.departure_date)
        h_canc = sum(1 for b in hb if b.status == "cancelled")
        h_non_canc = [b for b in hb if b.status not in {"cancelled", "no_show"}]
        hotel_comparisons.append(
            {
                "hotel_id": h.id,
                "hotel_name": h.name,
                "category": h.category,
                "total_bookings": len(hb),
                "cancellation_rate": round((h_canc / len(hb)) * 100.0, 2) if hb else 0.0,
                "occupancy_rate": round(min(100.0, (h_occ / h_cap) * 100.0), 2),
                "avg_adr": round(sum(b.adr for b in h_non_canc) / len(h_non_canc), 2) if h_non_canc else 0.0,
                "estimated_revenue": round(sum(b.estimated_total_revenue for b in h_non_canc), 2),
                "high_risk_count": sum(1 for b in hb if b.risk_level == "high" and b.status in {"pending", "confirmed"}),
            }
        )

    unread_alerts_q = db.query(func.count(Alert.id)).filter(Alert.is_read.is_(False))
    if scoped_id is not None:
        unread_alerts_q = unread_alerts_q.filter(Alert.hotel_id == scoped_id)
    unread_alerts_count = int(unread_alerts_q.scalar() or 0)

    recent_alerts_q = db.query(Alert)
    if scoped_id is not None:
        recent_alerts_q = recent_alerts_q.filter(Alert.hotel_id == scoped_id)
    recent_alerts = [
        {
            "id": a.id,
            "alert_type": a.alert_type,
            "priority": a.priority,
            "title": a.title,
            "message": a.message,
            "is_read": a.is_read,
            "created_at": a.created_at,
        }
        for a in recent_alerts_q.order_by(Alert.created_at.desc()).limit(6).all()
    ]

    insights = load_historical_insights()

    return {
        "data_source_note": "All operational KPIs are queried live from the StaySense AI database. Historical baseline figures are clearly separated from hotel_bookings.csv.",
        "kpis": {
            "total_bookings": total_bookings,
            "confirmed_bookings": confirmed_bookings,
            "cancelled_bookings": cancelled_bookings,
            "noshow_bookings": noshow_bookings,
            "cancellation_rate_pct": cancellation_rate,
            "noshow_rate_pct": noshow_rate,
            "occupancy_rate_pct": occupancy_rate,
            "occupied_rooms_today": occupied_today,
            "operational_room_capacity": capacity,
            "estimated_revenue": estimated_revenue,
            "avg_adr": avg_adr,
            "high_risk_bookings": high_risk_bookings,
            "unread_alerts": unread_alerts_count,
        },
        "upcoming_arrivals": upcoming_arrivals,
        "booking_trends": booking_trends,
        "hotel_comparisons": hotel_comparisons,
        "recent_alerts": recent_alerts,
        "historical_dataset_baseline": insights["dataset_summary"],
    }


@router.get("/risk-analysis")
def get_risk_analysis(
    hotel_id: int | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    arrival_from: date | None = Query(default=None),
    arrival_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = (
        _scoped_bookings_query(db, scoped_id)
        .options(joinedload(Booking.hotel), joinedload(Booking.guest))
        .filter(Booking.status.in_(["pending", "confirmed", "checked_in"]))
    )
    if risk_level:
        q = q.filter(Booking.risk_level == risk_level)
    if arrival_from:
        q = q.filter(Booking.arrival_date >= arrival_from)
    if arrival_to:
        q = q.filter(Booking.arrival_date <= arrival_to)

    bookings = q.order_by(Booking.cancellation_probability.desc().nullslast()).all()

    dist = {"low": 0, "medium": 0, "high": 0}
    by_hotel: dict[str, dict] = defaultdict(lambda: {"hotel_name": "", "low": 0, "medium": 0, "high": 0, "avg_prob": []})
    by_date: dict[str, dict] = defaultdict(lambda: {"arrival_date": "", "low": 0, "medium": 0, "high": 0, "total": 0})

    items = []
    for b in bookings:
        rl = b.risk_level or "low"
        prob = b.cancellation_probability or 0.0
        dist[rl] = dist.get(rl, 0) + 1
        hname = b.hotel.name if b.hotel else f"Hotel {b.hotel_id}"
        by_hotel[hname]["hotel_name"] = hname
        by_hotel[hname][rl] += 1
        by_hotel[hname]["avg_prob"].append(prob)

        dkey = b.arrival_date.isoformat()
        by_date[dkey]["arrival_date"] = dkey
        by_date[dkey][rl] += 1
        by_date[dkey]["total"] += 1

        factors = []
        if b.deposit_type == "No Deposit":
            factors.append("No Deposit")
        if b.lead_time > 60:
            factors.append(f"Long Lead ({b.lead_time}d)")
        if b.guest and b.guest.previous_cancellations > 0:
            factors.append(f"Prior Cancellations ({b.guest.previous_cancellations})")
        if b.total_of_special_requests == 0:
            factors.append("0 Special Requests")

        items.append(
            {
                "id": b.id,
                "booking_reference": b.booking_reference,
                "hotel_name": hname,
                "guest_name": b.guest.full_name if b.guest else "Guest",
                "arrival_date": dkey,
                "status": b.status,
                "deposit_type": b.deposit_type,
                "lead_time": b.lead_time,
                "adr": b.adr,
                "estimated_total_revenue": b.estimated_total_revenue,
                "cancellation_probability": round(prob, 4),
                "risk_level": rl,
                "risk_factors": factors,
            }
        )

    hotel_comparison = [
        {
            "hotel_name": v["hotel_name"],
            "low": v["low"],
            "medium": v["medium"],
            "high": v["high"],
            "avg_cancellation_probability": round(sum(v["avg_prob"]) / len(v["avg_prob"]), 4) if v["avg_prob"] else 0.0,
        }
        for v in by_hotel.values()
    ]
    date_comparison = [by_date[k] for k in sorted(by_date.keys())[:30]]

    return {
        "risk_distribution": dist,
        "total_analyzed": len(items),
        "hotel_comparison": hotel_comparison,
        "date_comparison": date_comparison,
        "bookings": items,
    }


@router.get("/occupancy")
def get_occupancy_forecast(
    hotel_id: int | None = Query(default=None),
    horizon_days: int = Query(default=30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    today = date.today()
    hist_start = today - timedelta(days=14)
    forecast_end = today + timedelta(days=horizon_days)

    capacity = _hotel_capacity(db, scoped_id)
    bookings = (
        _scoped_bookings_query(db, scoped_id)
        .filter(
            Booking.departure_date >= hist_start,
            Booking.arrival_date <= forecast_end,
            Booking.status.in_(["pending", "confirmed", "checked_in", "completed"]),
        )
        .all()
    )

    daily_series = []
    for offset in range(-14, horizon_days + 1):
        d = today + timedelta(days=offset)
        is_future = d > today
        # Actual confirmed/checked-in/completed rooms on date d
        actual_rooms = 0
        expected_rooms = 0.0
        for b in bookings:
            if b.arrival_date <= d < b.departure_date:
                if b.status in {"checked_in", "completed"}:
                    actual_rooms += 1
                    expected_rooms += 1.0
                elif b.status in {"confirmed", "pending"}:
                    if not is_future and b.status == "confirmed":
                        actual_rooms += 1
                    p_cancel = b.cancellation_probability if b.cancellation_probability is not None else 0.25
                    expected_rooms += max(0.0, 1.0 - p_cancel)

        actual_pct = round(min(100.0, (actual_rooms / capacity) * 100.0), 2) if not is_future else None
        confirmed_on_books_pct = round(min(100.0, (sum(1 for b in bookings if b.arrival_date <= d < b.departure_date and b.status in {"confirmed", "checked_in", "pending"}) / capacity) * 100.0), 2)
        expected_pct = round(min(100.0, (expected_rooms / capacity) * 100.0), 2)

        daily_series.append(
            {
                "date": d.isoformat(),
                "type": "forecast" if is_future else "actual",
                "actual_occupancy_pct": actual_pct,
                "booked_on_books_pct": confirmed_on_books_pct,
                "expected_occupancy_pct": expected_pct,
                "expected_rooms": round(expected_rooms, 1),
                "capacity": capacity,
            }
        )

    # Monthly aggregation across current year
    monthly_map: dict[str, dict] = defaultdict(lambda: {"month": "", "actual_nights": 0, "expected_nights": 0.0})
    for b in bookings:
        mkey = b.arrival_date.strftime("%Y-%m")
        nights = max(1, (b.departure_date - b.arrival_date).days)
        monthly_map[mkey]["month"] = mkey
        if b.status in {"checked_in", "completed"}:
            monthly_map[mkey]["actual_nights"] += nights
            monthly_map[mkey]["expected_nights"] += nights
        else:
            p_cancel = b.cancellation_probability if b.cancellation_probability is not None else 0.25
            monthly_map[mkey]["expected_nights"] += round(nights * (1.0 - p_cancel), 1)

    hq = db.query(Hotel)
    if scoped_id is not None:
        hq = hq.filter(Hotel.id == scoped_id)
    hotel_occupancy = []
    for h in hq.all():
        h_cap = _hotel_capacity(db, h.id)
        h_today = sum(
            1
            for b in bookings
            if b.hotel_id == h.id and b.status in {"checked_in", "confirmed"} and b.arrival_date <= today < b.departure_date
        )
        h_next7 = sum(
            max(0.0, 1.0 - (b.cancellation_probability or 0.25))
            for b in bookings
            if b.hotel_id == h.id
            and b.status in {"pending", "confirmed", "checked_in"}
            and b.arrival_date <= (today + timedelta(days=7))
            and b.departure_date > today
        ) / 7.0
        hotel_occupancy.append(
            {
                "hotel_id": h.id,
                "hotel_name": h.name,
                "capacity": h_cap,
                "current_occupancy_pct": round(min(100.0, (h_today / h_cap) * 100.0), 2),
                "expected_7d_avg_occupancy_pct": round(min(100.0, (h_next7 / h_cap) * 100.0), 2),
            }
        )

    insights = load_historical_insights()
    current_row = next((r for r in daily_series if r["date"] == today.isoformat()), None)

    return {
        "methodology_note": (
            "Actual occupancy reflects checked-in/completed stays. Expected occupancy adjusts active & upcoming "
            "bookings by (1 - ML cancellation probability) over operational room capacity."
        ),
        "horizon_days": horizon_days,
        "current_occupancy_pct": current_row["actual_occupancy_pct"] if current_row else 0.0,
        "expected_occupancy_next_period_pct": round(
            sum(r["expected_occupancy_pct"] for r in daily_series if r["type"] == "forecast")
            / max(1, sum(1 for r in daily_series if r["type"] == "forecast")),
            2,
        ),
        "operational_capacity": capacity,
        "daily_trend": daily_series,
        "monthly_trend": [monthly_map[k] for k in sorted(monthly_map.keys())],
        "hotel_wise": hotel_occupancy,
        "historical_monthly_baseline": insights["monthly_seasonality"],
    }


@router.get("/revenue")
def get_revenue_analytics(
    hotel_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    bookings = (
        _scoped_bookings_query(db, scoped_id)
        .options(joinedload(Booking.hotel))
        .all()
    )

    completed_bookings = [b for b in bookings if b.status in {"completed", "checked_in"}]
    upcoming_active = [b for b in bookings if b.status in {"pending", "confirmed"}]
    cancelled_bookings = [b for b in bookings if b.status in {"cancelled", "no_show"}]

    historical_estimated_revenue = round(sum(b.estimated_total_revenue for b in completed_bookings), 2)
    gross_pipeline_revenue = round(sum(b.estimated_total_revenue for b in upcoming_active), 2)
    risk_adjusted_expected_revenue = round(
        sum(b.estimated_total_revenue * (1.0 - (b.cancellation_probability or 0.25)) for b in upcoming_active),
        2,
    )
    revenue_at_risk = round(gross_pipeline_revenue - risk_adjusted_expected_revenue, 2)
    lost_to_cancellations_est = round(sum(b.estimated_total_revenue for b in cancelled_bookings), 2)

    all_non_canc = completed_bookings + upcoming_active
    avg_adr = round(sum(b.adr for b in all_non_canc) / len(all_non_canc), 2) if all_non_canc else 0.0

    # Daily & monthly trends
    monthly_rev: dict[str, dict] = defaultdict(
        lambda: {"month": "", "historical_estimated": 0.0, "expected_forecast": 0.0, "gross_pipeline": 0.0, "avg_adr": []}
    )
    for b in all_non_canc:
        mkey = b.arrival_date.strftime("%Y-%m")
        monthly_rev[mkey]["month"] = mkey
        monthly_rev[mkey]["avg_adr"].append(b.adr)
        if b.status in {"completed", "checked_in"}:
            monthly_rev[mkey]["historical_estimated"] += b.estimated_total_revenue
        else:
            p_cancel = b.cancellation_probability if b.cancellation_probability is not None else 0.25
            monthly_rev[mkey]["gross_pipeline"] += b.estimated_total_revenue
            monthly_rev[mkey]["expected_forecast"] += b.estimated_total_revenue * (1.0 - p_cancel)

    monthly_series = [
        {
            "month": v["month"],
            "historical_estimated": round(v["historical_estimated"], 2),
            "expected_forecast": round(v["expected_forecast"], 2),
            "gross_pipeline": round(v["gross_pipeline"], 2),
            "avg_adr": round(sum(v["avg_adr"]) / len(v["avg_adr"]), 2) if v["avg_adr"] else 0.0,
        }
        for k, v in sorted(monthly_rev.items())
    ]

    # Hotel-wise revenue comparison
    hq = db.query(Hotel)
    if scoped_id is not None:
        hq = hq.filter(Hotel.id == scoped_id)
    hotel_comparison = []
    for h in hq.all():
        h_comp = [b for b in completed_bookings if b.hotel_id == h.id]
        h_up = [b for b in upcoming_active if b.hotel_id == h.id]
        h_all = h_comp + h_up
        hotel_comparison.append(
            {
                "hotel_name": h.name,
                "category": h.category,
                "historical_estimated": round(sum(b.estimated_total_revenue for b in h_comp), 2),
                "expected_forecast": round(
                    sum(b.estimated_total_revenue * (1.0 - (b.cancellation_probability or 0.25)) for b in h_up), 2
                ),
                "avg_adr": round(sum(b.adr for b in h_all) / len(h_all), 2) if h_all else 0.0,
            }
        )

    insights = load_historical_insights()
    return {
        "disclaimer": (
            "All revenue values are estimated from ADR × stay nights. ADR is not treated as confirmed collected payment."
        ),
        "summary": {
            "historical_estimated_revenue": historical_estimated_revenue,
            "gross_upcoming_pipeline": gross_pipeline_revenue,
            "expected_forecast_revenue": risk_adjusted_expected_revenue,
            "estimated_revenue_at_risk": revenue_at_risk,
            "cancelled_estimated_loss": lost_to_cancellations_est,
            "average_adr": avg_adr,
        },
        "monthly_trends": monthly_series,
        "hotel_comparisons": hotel_comparison,
        "historical_dataset_adr_by_month": insights["monthly_seasonality"],
    }


@router.get("/seasonal-demand")
def get_seasonal_demand(
    hotel_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    insights = load_historical_insights()

    bookings = _scoped_bookings_query(db, scoped_id).all()
    live_by_month: dict[str, dict] = defaultdict(lambda: {"month": "", "bookings": 0, "cancellations": 0, "avg_adr": []})
    for b in bookings:
        m = b.arrival_date.strftime("%B")
        live_by_month[m]["month"] = m
        live_by_month[m]["bookings"] += 1
        if b.status == "cancelled":
            live_by_month[m]["cancellations"] += 1
        live_by_month[m]["avg_adr"].append(b.adr)

    live_monthly = [
        {
            "month": v["month"],
            "bookings": v["bookings"],
            "cancellations": v["cancellations"],
            "avg_adr": round(sum(v["avg_adr"]) / len(v["avg_adr"]), 2) if v["avg_adr"] else 0.0,
        }
        for v in live_by_month.values()
    ]

    return {
        "historical_dataset": insights,
        "live_operational_summary": {
            "total_operational_bookings": len(bookings),
            "by_month": live_monthly,
        },
    }


@router.get("/prevention", response_model=list[PreventionRecommendationOut])
def list_prevention_recommendations(
    hotel_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = (
        db.query(PreventionRecommendation)
        .join(Booking)
        .options(joinedload(PreventionRecommendation.booking).joinedload(Booking.guest))
        .filter(Booking.status.in_(["pending", "confirmed"]))
    )
    if scoped_id is not None:
        q = q.filter(PreventionRecommendation.hotel_id == scoped_id)
    if status_filter:
        q = q.filter(PreventionRecommendation.status == status_filter)

    recs = q.order_by(PreventionRecommendation.risk_score.desc(), PreventionRecommendation.created_at.desc()).all()
    return [
        PreventionRecommendationOut(
            id=r.id,
            booking_id=r.booking_id,
            hotel_id=r.hotel_id,
            booking_reference=r.booking.booking_reference if r.booking else None,
            guest_name=r.booking.guest.full_name if r.booking and r.booking.guest else None,
            arrival_date=r.booking.arrival_date.isoformat() if r.booking else None,
            risk_score=r.risk_score,
            action_type=r.action_type,
            title=r.title,
            rationale=r.rationale,
            status=r.status,
            actioned_by_id=r.actioned_by_id,
            actioned_at=r.actioned_at,
            created_at=r.created_at,
        )
        for r in recs
    ]


@router.patch("/prevention/{rec_id}", response_model=PreventionRecommendationOut)
def update_prevention_status(
    rec_id: int,
    payload: PreventionStatusUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(PreventionRecommendation)
        .options(joinedload(PreventionRecommendation.booking).joinedload(Booking.guest))
        .filter(PreventionRecommendation.id == rec_id)
        .first()
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prevention recommendation not found.")
    enforce_hotel_scope(current_user, rec.hotel_id)

    rec.status = payload.status
    rec.actioned_by_id = current_user.id
    rec.actioned_at = datetime.now(timezone.utc)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="prevention_recommendation_action",
        entity_type="prevention_recommendation",
        entity_id=rec.id,
        details={"status": payload.status, "booking_id": rec.booking_id},
    )
    db.commit()
    db.refresh(rec)
    return PreventionRecommendationOut(
        id=rec.id,
        booking_id=rec.booking_id,
        hotel_id=rec.hotel_id,
        booking_reference=rec.booking.booking_reference if rec.booking else None,
        guest_name=rec.booking.guest.full_name if rec.booking and rec.booking.guest else None,
        arrival_date=rec.booking.arrival_date.isoformat() if rec.booking else None,
        risk_score=rec.risk_score,
        action_type=rec.action_type,
        title=rec.title,
        rationale=rec.rationale,
        status=rec.status,
        actioned_by_id=rec.actioned_by_id,
        actioned_at=rec.actioned_at,
        created_at=rec.created_at,
    )
