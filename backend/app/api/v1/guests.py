"""Guest management routes with role-based PII protection."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.deps import (
    ROLE_HOTEL_MANAGER,
    ROLE_HOTEL_STAFF,
    ROLE_SUPER_ADMIN,
    require_roles,
)
from app.database import get_db
from app.models.booking import Booking
from app.models.guest import Guest
from app.models.user import User
from app.schemas.booking import BookingOut
from app.schemas.guest import GuestCreate, GuestOut, GuestUpdate
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/guests", tags=["Guests"])


def _to_guest_out(db: Session, guest: Guest) -> GuestOut:
    total = db.query(func.count(Booking.id)).filter(Booking.guest_id == guest.id).scalar() or 0
    return GuestOut(
        id=guest.id,
        full_name=guest.full_name,
        email=guest.email,
        phone=guest.phone,
        country=guest.country,
        is_repeated_guest=guest.is_repeated_guest,
        previous_cancellations=guest.previous_cancellations,
        previous_bookings_not_canceled=guest.previous_bookings_not_canceled,
        preferences=guest.preferences or {},
        notes=guest.notes,
        total_operational_bookings=int(total),
        created_at=guest.created_at,
        updated_at=guest.updated_at,
    )


@router.get("", response_model=list[GuestOut])
def list_guests(
    search: str | None = Query(default=None),
    repeated_only: bool = Query(default=False),
    country: str | None = Query(default=None),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    q = db.query(Guest)
    if current_user.role.name != ROLE_SUPER_ADMIN and current_user.assigned_hotel_id:
        # Hotel Manager/Staff see guests who booked at their hotel OR newly created profiles with 0 bookings
        booked_guest_ids = (
            db.query(Booking.guest_id)
            .filter(Booking.hotel_id == current_user.assigned_hotel_id)
            .distinct()
        )
        all_booked_ids = db.query(Booking.guest_id).distinct()
        q = q.filter(or_(Guest.id.in_(booked_guest_ids), ~Guest.id.in_(all_booked_ids)))

    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(or_(Guest.full_name.ilike(pattern), Guest.email.ilike(pattern), Guest.country.ilike(pattern)))
    if repeated_only:
        q = q.filter(Guest.is_repeated_guest.is_(True))
    if country:
        q = q.filter(Guest.country == country.strip().upper())

    guests = q.order_by(Guest.id.desc()).limit(200).all()
    return [_to_guest_out(db, g) for g in guests]


@router.post("", response_model=GuestOut, status_code=status.HTTP_201_CREATED)
def create_guest(
    payload: GuestCreate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(Guest).filter(Guest.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A guest with this email already exists.")

    guest = Guest(**payload.model_dump())
    guest.email = email
    guest.full_name = guest.full_name.strip()
    guest.country = guest.country.strip().upper()
    db.add(guest)
    db.flush()
    log_audit_event(
        db,
        user_id=current_user.id,
        action="create_guest",
        entity_type="guest",
        entity_id=guest.id,
        details={"email": email},
    )
    db.commit()
    db.refresh(guest)
    return _to_guest_out(db, guest)


@router.get("/{guest_id}")
def get_guest_profile(
    guest_id: int,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    guest = db.query(Guest).filter(Guest.id == guest_id).first()
    if guest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guest not found.")

    bq = db.query(Booking).filter(Booking.guest_id == guest_id)
    if current_user.role.name != ROLE_SUPER_ADMIN and current_user.assigned_hotel_id:
        bq = bq.filter(Booking.hotel_id == current_user.assigned_hotel_id)

    bookings = bq.order_by(Booking.arrival_date.desc()).all()
    booking_items = [
        BookingOut(
            id=b.id,
            booking_reference=b.booking_reference,
            hotel_id=b.hotel_id,
            hotel_name=b.hotel.name if b.hotel else None,
            room_id=b.room_id,
            room_number=b.room.room_number if b.room else None,
            guest_id=b.guest_id,
            guest_name=guest.full_name,
            guest_email=guest.email,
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
        for b in bookings
    ]
    return {"guest": _to_guest_out(db, guest), "bookings": booking_items}


@router.patch("/{guest_id}", response_model=GuestOut)
def update_guest(
    guest_id: int,
    payload: GuestUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    guest = db.query(Guest).filter(Guest.id == guest_id).first()
    if guest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guest not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"]:
        email = updates["email"].lower().strip()
        if db.query(Guest).filter(Guest.email == email, Guest.id != guest_id).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already belongs to another guest.")
        updates["email"] = email

    for k, v in updates.items():
        setattr(guest, k, v)

    log_audit_event(
        db,
        user_id=current_user.id,
        action="update_guest",
        entity_type="guest",
        entity_id=guest.id,
        details=updates,
    )
    db.commit()
    db.refresh(guest)
    return _to_guest_out(db, guest)
