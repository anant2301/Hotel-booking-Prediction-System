"""Booking management, lifecycle transitions, and automatic ML risk scoring."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.v1.rooms import is_room_available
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
from app.models.booking import Booking, BookingStatusHistory
from app.models.guest import Guest
from app.models.hotel import Hotel, Room
from app.models.ml_ops import Alert, ModelVersion, Prediction, PreventionRecommendation
from app.models.user import User
from app.schemas.booking import (
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingStatusActionRequest,
    BookingUpdate,
)
from app.services.audit_service import log_audit_event
from app.services.ml_service import (
    assess_noshow_risk,
    build_prevention_recommendations,
    predict_cancellation_single,
)
from app.services.settings_service import get_risk_thresholds

router = APIRouter(prefix="/bookings", tags=["Bookings"])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _compute_stay_nights(arrival: date, departure: date) -> tuple[int, int]:
    """Count weekend nights (Fri/Sat) and week nights (Sun-Thu) across stay."""
    weekend = 0
    week = 0
    cur = arrival
    while cur < departure:
        # In hospitality analytics, Fri(4) & Sat(5) are weekend nights
        if cur.weekday() in (4, 5):
            weekend += 1
        else:
            week += 1
        cur += timedelta(days=1)
    return weekend, week


def _booking_to_ml_payload(booking: Booking, hotel: Hotel, guest: Guest) -> dict:
    return {
        "hotel": hotel.category,
        "lead_time": booking.lead_time,
        "arrival_date_month": booking.arrival_date.strftime("%B"),
        "arrival_date_week_number": int(booking.arrival_date.isocalendar().week),
        "arrival_date_day_of_month": booking.arrival_date.day,
        "stays_in_weekend_nights": booking.stays_in_weekend_nights,
        "stays_in_week_nights": booking.stays_in_week_nights,
        "adults": booking.adults,
        "children": booking.children,
        "babies": booking.babies,
        "meal": booking.meal,
        "country": guest.country,
        "market_segment": booking.market_segment,
        "distribution_channel": booking.distribution_channel,
        "is_repeated_guest": 1 if guest.is_repeated_guest else 0,
        "previous_cancellations": guest.previous_cancellations,
        "previous_bookings_not_canceled": guest.previous_bookings_not_canceled,
        "reserved_room_type": booking.reserved_room_type,
        "deposit_type": booking.deposit_type,
        "customer_type": booking.customer_type,
        "adr": booking.adr,
        "required_car_parking_spaces": booking.required_car_parking_spaces,
        "total_of_special_requests": booking.total_of_special_requests,
        "booking_changes": booking.booking_changes,
        "days_in_waiting_list": booking.days_in_waiting_list,
    }


def _score_booking_ml(db: Session, booking: Booking, hotel: Hotel, guest: Guest, user_id: int | None) -> None:
    thresholds = get_risk_thresholds(db)
    payload = _booking_to_ml_payload(booking, hotel, guest)
    canc_res = predict_cancellation_single(
        payload,
        low_max=thresholds["low_max"],
        medium_max=thresholds["medium_max"],
    )
    ns_res = assess_noshow_risk(payload)

    booking.cancellation_probability = canc_res["cancellation_probability"]
    booking.risk_level = canc_res["risk_level"]
    booking.noshow_probability = ns_res["noshow_probability"]
    booking.noshow_risk_level = ns_res["risk_level"]

    mv = db.query(ModelVersion).filter(ModelVersion.target_name == "is_canceled", ModelVersion.is_active.is_(True)).first()
    db.add(
        Prediction(
            booking_id=booking.id,
            model_version_id=mv.id if mv else None,
            prediction_type="cancellation",
            probability=canc_res["cancellation_probability"],
            predicted_outcome=canc_res["predicted_outcome"],
            risk_level=canc_res["risk_level"],
            input_payload=payload,
            explanation=canc_res["explanation"],
            recommended_action=canc_res["recommended_action"],
            created_by_id=user_id,
        )
    )

    # Clear pending auto-generated recommendations for this booking and refresh
    db.query(PreventionRecommendation).filter(
        PreventionRecommendation.booking_id == booking.id,
        PreventionRecommendation.status == "pending",
    ).delete()
    for rec in build_prevention_recommendations(payload, canc_res["cancellation_probability"], canc_res["risk_level"]):
        db.add(
            PreventionRecommendation(
                booking_id=booking.id,
                hotel_id=booking.hotel_id,
                risk_score=canc_res["cancellation_probability"],
                action_type=rec["action_type"],
                title=rec["title"],
                rationale=rec["rationale"],
                status="pending",
            )
        )

    if canc_res["risk_level"] == "high":
        db.add(
            Alert(
                hotel_id=booking.hotel_id,
                booking_id=booking.id,
                alert_type="high_cancellation_risk",
                priority="high",
                title=f"High Cancellation Risk: {booking.booking_reference}",
                message=(
                    f"{guest.full_name} ({hotel.name}, arrival {booking.arrival_date.isoformat()}) "
                    f"scored {canc_res['cancellation_percentage']:.1f}% cancellation probability."
                ),
            )
        )
    if ns_res["risk_level"] == "high":
        db.add(
            Alert(
                hotel_id=booking.hotel_id,
                booking_id=booking.id,
                alert_type="high_noshow_risk",
                priority="medium",
                title=f"Elevated No-Show Indicator: {booking.booking_reference}",
                message=(
                    f"Rule-based indicator flagged elevated no-show risk ({ns_res['noshow_percentage']:.1f}%) "
                    f"for {guest.full_name} arriving {booking.arrival_date.isoformat()}."
                ),
            )
        )


def _to_booking_out(b: Booking) -> BookingOut:
    return BookingOut(
        id=b.id,
        booking_reference=b.booking_reference,
        hotel_id=b.hotel_id,
        hotel_name=b.hotel.name if b.hotel else None,
        room_id=b.room_id,
        room_number=b.room.room_number if b.room else None,
        guest_id=b.guest_id,
        guest_name=b.guest.full_name if b.guest else None,
        guest_email=b.guest.email if b.guest else None,
        status=b.status,
        arrival_date=b.arrival_date,
        departure_date=b.departure_date,
        lead_time=b.lead_time,
        stays_in_weekend_nights=b.stays_in_weekend_nights,
        stays_in_week_nights=b.stays_in_week_nights,
        adults=b.adults,
        children=b.children,
        babies=b.babies,
        meal=b.meal,
        market_segment=b.market_segment,
        distribution_channel=b.distribution_channel,
        reserved_room_type=b.reserved_room_type,
        deposit_type=b.deposit_type,
        customer_type=b.customer_type,
        adr=b.adr,
        estimated_total_revenue=b.estimated_total_revenue,
        required_car_parking_spaces=b.required_car_parking_spaces,
        total_of_special_requests=b.total_of_special_requests,
        booking_changes=b.booking_changes,
        days_in_waiting_list=b.days_in_waiting_list,
        cancellation_probability=b.cancellation_probability,
        risk_level=b.risk_level,
        noshow_probability=b.noshow_probability,
        noshow_risk_level=b.noshow_risk_level,
        special_notes=b.special_notes,
        confirmed_at=b.confirmed_at,
        checked_in_at=b.checked_in_at,
        checked_out_at=b.checked_out_at,
        cancelled_at=b.cancelled_at,
        no_show_at=b.no_show_at,
        created_at=b.created_at,
        updated_at=b.updated_at,
    )


@router.get("", response_model=list[BookingOut])
def list_bookings(
    hotel_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    arrival_from: date | None = Query(default=None),
    arrival_to: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = (
        db.query(Booking)
        .options(joinedload(Booking.hotel), joinedload(Booking.room), joinedload(Booking.guest))
    )
    if scoped_id is not None:
        q = q.filter(Booking.hotel_id == scoped_id)
    if status_filter:
        q = q.filter(Booking.status == status_filter)
    if risk_level:
        q = q.filter(Booking.risk_level == risk_level)
    if arrival_from:
        q = q.filter(Booking.arrival_date >= arrival_from)
    if arrival_to:
        q = q.filter(Booking.arrival_date <= arrival_to)
    if search:
        pat = f"%{search.strip()}%"
        q = q.join(Guest).filter(
            or_(Booking.booking_reference.ilike(pat), Guest.full_name.ilike(pat), Guest.email.ilike(pat))
        )

    bookings = q.order_by(Booking.arrival_date.desc(), Booking.id.desc()).offset(offset).limit(limit).all()
    return [_to_booking_out(b) for b in bookings]


@router.post("", response_model=BookingDetailOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    enforce_hotel_scope(current_user, payload.hotel_id)
    hotel = db.query(Hotel).filter(Hotel.id == payload.hotel_id).first()
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found.")
    guest = db.query(Guest).filter(Guest.id == payload.guest_id).first()
    if guest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guest not found.")

    if payload.room_id is not None:
        room = db.query(Room).filter(Room.id == payload.room_id, Room.hotel_id == payload.hotel_id).first()
        if room is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found in the selected hotel.")
        if not is_room_available(db, room, payload.arrival_date, payload.departure_date):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Room {room.room_number} is not available for the requested dates.",
            )

    weekend_nights, week_nights = _compute_stay_nights(payload.arrival_date, payload.departure_date)
    total_nights = weekend_nights + week_nights
    computed_lead = (
        payload.lead_time
        if payload.lead_time is not None
        else max(0, (payload.arrival_date - date.today()).days)
    )
    initial_status = "confirmed" if payload.auto_confirm else "pending"
    ref = f"SS-{payload.arrival_date.strftime('%y%m')}-{uuid.uuid4().hex[:6].upper()}"

    booking = Booking(
        booking_reference=ref,
        hotel_id=payload.hotel_id,
        room_id=payload.room_id,
        guest_id=payload.guest_id,
        status=initial_status,
        arrival_date=payload.arrival_date,
        departure_date=payload.departure_date,
        lead_time=computed_lead,
        stays_in_weekend_nights=weekend_nights,
        stays_in_week_nights=week_nights,
        adults=payload.adults,
        children=payload.children,
        babies=payload.babies,
        meal=payload.meal,
        market_segment=payload.market_segment,
        distribution_channel=payload.distribution_channel,
        reserved_room_type=payload.reserved_room_type.upper(),
        deposit_type=payload.deposit_type,
        customer_type=payload.customer_type,
        adr=payload.adr,
        estimated_total_revenue=round(payload.adr * total_nights, 2),
        required_car_parking_spaces=payload.required_car_parking_spaces,
        total_of_special_requests=payload.total_of_special_requests,
        booking_changes=payload.booking_changes,
        days_in_waiting_list=payload.days_in_waiting_list,
        special_notes=payload.special_notes,
        confirmed_at=utcnow() if initial_status == "confirmed" else None,
        created_by_id=current_user.id,
    )
    db.add(booking)
    db.flush()

    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=None,
            to_status=initial_status,
            reason="Booking created",
            changed_by_id=current_user.id,
        )
    )
    _score_booking_ml(db, booking, hotel, guest, current_user.id)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="create_booking",
        entity_type="booking",
        entity_id=booking.id,
        details={"booking_reference": ref, "status": initial_status},
    )
    db.commit()
    return get_booking_detail(booking.id, current_user, db)


@router.get("/{booking_id}", response_model=BookingDetailOut)
def get_booking_detail(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = (
        db.query(Booking)
        .options(
            joinedload(Booking.hotel),
            joinedload(Booking.room),
            joinedload(Booking.guest),
            joinedload(Booking.status_history),
        )
        .filter(Booking.id == booking_id)
        .first()
    )
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)

    base = _to_booking_out(booking).model_dump()
    base["status_history"] = sorted(booking.status_history, key=lambda h: h.changed_at, reverse=True)
    return BookingDetailOut(**base)


@router.patch("/{booking_id}", response_model=BookingDetailOut)
def update_booking(
    booking_id: int,
    payload: BookingUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = (
        db.query(Booking)
        .options(joinedload(Booking.hotel), joinedload(Booking.guest))
        .filter(Booking.id == booking_id)
        .first()
    )
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)

    if booking.status in {"completed", "cancelled", "no_show"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot modify a booking in '{booking.status}' state.",
        )

    updates = payload.model_dump(exclude_unset=True)
    new_arrival = updates.get("arrival_date", booking.arrival_date)
    new_departure = updates.get("departure_date", booking.departure_date)
    if new_departure <= new_arrival:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="departure_date must follow arrival_date.")

    new_room_id = updates.get("room_id", booking.room_id)
    if new_room_id is not None:
        room = db.query(Room).filter(Room.id == new_room_id, Room.hotel_id == booking.hotel_id).first()
        if room is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found in hotel.")
        if not is_room_available(db, room, new_arrival, new_departure, exclude_booking_id=booking.id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Selected room is unavailable for these dates.")

    for k, v in updates.items():
        setattr(booking, k, v)

    weekend, week = _compute_stay_nights(booking.arrival_date, booking.departure_date)
    booking.stays_in_weekend_nights = weekend
    booking.stays_in_week_nights = week
    booking.estimated_total_revenue = round(booking.adr * (weekend + week), 2)
    booking.booking_changes += 1

    _score_booking_ml(db, booking, booking.hotel, booking.guest, current_user.id)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="update_booking",
        entity_type="booking",
        entity_id=booking.id,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    return get_booking_detail(booking.id, current_user, db)


def _transition_booking(
    db: Session,
    *,
    booking: Booking,
    target_status: str,
    allowed_from: set[str],
    user: User,
    reason: str | None,
) -> Booking:
    if booking.status not in allowed_from:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition booking from '{booking.status}' to '{target_status}'.",
        )
    old_status = booking.status
    booking.status = target_status
    now = utcnow()
    if target_status == "confirmed":
        booking.confirmed_at = now
    elif target_status == "checked_in":
        booking.checked_in_at = now
    elif target_status == "completed":
        booking.checked_out_at = now
        if booking.guest:
            booking.guest.previous_bookings_not_canceled += 1
            booking.guest.is_repeated_guest = True
    elif target_status == "cancelled":
        booking.cancelled_at = now
        if booking.guest:
            booking.guest.previous_cancellations += 1
    elif target_status == "no_show":
        booking.no_show_at = now
        if booking.guest:
            booking.guest.previous_cancellations += 1

    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=old_status,
            to_status=target_status,
            reason=reason,
            changed_by_id=user.id,
        )
    )
    db.add(
        Alert(
            hotel_id=booking.hotel_id,
            booking_id=booking.id,
            alert_type="booking_status_change",
            priority="low" if target_status in {"confirmed", "checked_in", "completed"} else "medium",
            title=f"Booking {booking.booking_reference} → {target_status.replace('_', ' ').title()}",
            message=f"Status updated from {old_status} to {target_status}." + (f" Note: {reason}" if reason else ""),
        )
    )
    log_audit_event(
        db,
        user_id=user.id,
        action=f"booking_{target_status}",
        entity_type="booking",
        entity_id=booking.id,
        details={"from": old_status, "to": target_status, "reason": reason},
    )
    return booking


@router.post("/{booking_id}/confirm", response_model=BookingDetailOut)
def confirm_booking(
    booking_id: int,
    payload: BookingStatusActionRequest | None = None,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).options(joinedload(Booking.guest)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)
    _transition_booking(
        db,
        booking=booking,
        target_status="confirmed",
        allowed_from={"pending"},
        user=current_user,
        reason=payload.reason if payload else "Reservation confirmed",
    )
    db.commit()
    return get_booking_detail(booking_id, current_user, db)


@router.post("/{booking_id}/check-in", response_model=BookingDetailOut)
def check_in_booking(
    booking_id: int,
    payload: BookingStatusActionRequest | None = None,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).options(joinedload(Booking.guest)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)

    if booking.room_id is None:
        # Auto-assign first available room matching reserved_room_type or capacity
        candidates = (
            db.query(Room)
            .filter(Room.hotel_id == booking.hotel_id, Room.maintenance_status == "operational")
            .all()
        )
        chosen = None
        for r in candidates:
            if r.room_type == booking.reserved_room_type and is_room_available(
                db, r, booking.arrival_date, booking.departure_date, exclude_booking_id=booking.id
            ):
                chosen = r
                break
        if chosen is None:
            for r in candidates:
                if r.capacity >= (booking.adults + booking.children + booking.babies) and is_room_available(
                    db, r, booking.arrival_date, booking.departure_date, exclude_booking_id=booking.id
                ):
                    chosen = r
                    break
        if chosen is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No operational rooms available for check-in on these dates.",
            )
        booking.room_id = chosen.id

    _transition_booking(
        db,
        booking=booking,
        target_status="checked_in",
        allowed_from={"confirmed"},
        user=current_user,
        reason=payload.reason if payload else "Guest checked in",
    )
    db.commit()
    return get_booking_detail(booking_id, current_user, db)


@router.post("/{booking_id}/check-out", response_model=BookingDetailOut)
def check_out_booking(
    booking_id: int,
    payload: BookingStatusActionRequest | None = None,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).options(joinedload(Booking.guest)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)
    _transition_booking(
        db,
        booking=booking,
        target_status="completed",
        allowed_from={"checked_in"},
        user=current_user,
        reason=payload.reason if payload else "Guest checked out",
    )
    db.commit()
    return get_booking_detail(booking_id, current_user, db)


@router.post("/{booking_id}/cancel", response_model=BookingDetailOut)
def cancel_booking(
    booking_id: int,
    payload: BookingStatusActionRequest | None = None,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).options(joinedload(Booking.guest)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)
    _transition_booking(
        db,
        booking=booking,
        target_status="cancelled",
        allowed_from={"pending", "confirmed"},
        user=current_user,
        reason=payload.reason if payload else "Cancelled by guest/operator",
    )
    db.commit()
    return get_booking_detail(booking_id, current_user, db)


@router.post("/{booking_id}/no-show", response_model=BookingDetailOut)
def mark_no_show_booking(
    booking_id: int,
    payload: BookingStatusActionRequest | None = None,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).options(joinedload(Booking.guest)).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    enforce_hotel_scope(current_user, booking.hotel_id)
    _transition_booking(
        db,
        booking=booking,
        target_status="no_show",
        allowed_from={"pending", "confirmed"},
        user=current_user,
        reason=payload.reason if payload else "Guest did not arrive",
    )
    db.commit()
    return get_booking_detail(booking_id, current_user, db)
