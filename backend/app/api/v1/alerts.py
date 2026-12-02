"""Automated operational alerts endpoints."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import enforce_hotel_scope, get_current_user, resolve_scoped_hotel_id
from app.database import get_db
from app.models.booking import Booking
from app.models.hotel import Hotel, Room
from app.models.ml_ops import Alert
from app.models.user import User
from app.schemas.prediction import AlertOut

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertOut])
def list_alerts(
    hotel_id: int | None = Query(default=None),
    alert_type: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    is_read: bool | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = db.query(Alert)
    if scoped_id is not None:
        q = q.filter(Alert.hotel_id == scoped_id)
    if alert_type:
        q = q.filter(Alert.alert_type == alert_type)
    if priority:
        q = q.filter(Alert.priority == priority)
    if is_read is not None:
        q = q.filter(Alert.is_read.is_(is_read))
    return q.order_by(Alert.is_read.asc(), Alert.created_at.desc()).limit(200).all()


@router.patch("/{alert_id}/read", response_model=AlertOut)
def mark_alert_read(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    enforce_hotel_scope(current_user, alert.hotel_id)
    alert.is_read = True
    alert.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/mark-all-read")
def mark_all_alerts_read(
    hotel_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = db.query(Alert).filter(Alert.is_read.is_(False))
    if scoped_id is not None:
        q = q.filter(Alert.hotel_id == scoped_id)
    now = datetime.now(timezone.utc)
    count = q.update({"is_read": True, "read_at": now}, synchronize_session=False)
    db.commit()
    return {"marked_read": count}


@router.post("/scan")
def scan_operational_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Scan current operational state for upcoming arrivals, high risk, maintenance, and occupancy extremes."""
    scoped_id = resolve_scoped_hotel_id(current_user, None)
    today = date.today()
    created = 0

    # Upcoming arrivals within 48 hours
    bq = db.query(Booking).filter(
        Booking.status.in_(["pending", "confirmed"]),
        Booking.arrival_date >= today,
        Booking.arrival_date <= today + timedelta(days=2),
    )
    if scoped_id is not None:
        bq = bq.filter(Booking.hotel_id == scoped_id)

    for b in bq.all():
        exists = (
            db.query(Alert.id)
            .filter(Alert.booking_id == b.id, Alert.alert_type == "upcoming_arrival", Alert.is_read.is_(False))
            .first()
        )
        if not exists:
            db.add(
                Alert(
                    hotel_id=b.hotel_id,
                    booking_id=b.id,
                    alert_type="upcoming_arrival",
                    priority="high" if b.risk_level == "high" else "low",
                    title=f"Upcoming Arrival ({b.arrival_date.isoformat()}): {b.booking_reference}",
                    message=f"Reservation status is '{b.status}' with cancellation risk '{b.risk_level or 'low'}'.",
                )
            )
            created += 1

    # Hotel occupancy threshold alerts (<25% low occupancy or >85% high demand)
    hq = db.query(Hotel).filter(Hotel.operational_status == "active")
    if scoped_id is not None:
        hq = hq.filter(Hotel.id == scoped_id)
    for h in hq.all():
        cap = db.query(Room).filter(Room.hotel_id == h.id, Room.maintenance_status == "operational").count() or h.total_room_capacity
        occ = (
            db.query(Booking)
            .filter(
                Booking.hotel_id == h.id,
                Booking.status.in_(["confirmed", "checked_in"]),
                Booking.arrival_date <= today,
                Booking.departure_date > today,
            )
            .count()
        )
        pct = (occ / max(cap, 1)) * 100.0
        if pct >= 85.0:
            exists = (
                db.query(Alert.id)
                .filter(Alert.hotel_id == h.id, Alert.alert_type == "high_demand", Alert.is_read.is_(False))
                .first()
            )
            if not exists:
                db.add(
                    Alert(
                        hotel_id=h.id,
                        alert_type="high_demand",
                        priority="high",
                        title=f"High Demand Alert: {h.name} ({pct:.0f}% occupancy)",
                        message="Occupancy exceeds 85%. Prioritize confirming high-risk pending bookings.",
                    )
                )
                created += 1
        elif pct <= 20.0:
            exists = (
                db.query(Alert.id)
                .filter(Alert.hotel_id == h.id, Alert.alert_type == "low_occupancy", Alert.is_read.is_(False))
                .first()
            )
            if not exists:
                db.add(
                    Alert(
                        hotel_id=h.id,
                        alert_type="low_occupancy",
                        priority="low",
                        title=f"Low Occupancy Notice: {h.name} ({pct:.0f}% today)",
                        message="Operational occupancy is below 20% for today's window.",
                    )
                )
                created += 1

    db.commit()
    return {"alerts_created": created}
