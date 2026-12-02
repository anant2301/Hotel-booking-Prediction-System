"""Room management, real availability checks, and Smart Room Recommendations."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.deps import (
    ROLE_DATA_ANALYST,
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
from app.models.guest import Guest
from app.models.hotel import Hotel, Room
from app.models.ml_ops import Alert
from app.models.user import User
from app.schemas.hotel import RoomCreate, RoomOut, RoomRecommendationOut, RoomUpdate
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/rooms", tags=["Rooms"])

ACTIVE_OCCUPANCY_STATUSES = {"pending", "confirmed", "checked_in"}


def is_room_available(
    db: Session,
    room: Room,
    check_in: date,
    check_out: date,
    exclude_booking_id: int | None = None,
) -> bool:
    if room.maintenance_status != "operational":
        return False
    q = db.query(Booking.id).filter(
        Booking.room_id == room.id,
        Booking.status.in_(ACTIVE_OCCUPANCY_STATUSES),
        Booking.arrival_date < check_out,
        Booking.departure_date > check_in,
    )
    if exclude_booking_id is not None:
        q = q.filter(Booking.id != exclude_booking_id)
    return q.first() is None


def _to_room_out(
    db: Session,
    room: Room,
    check_in: date | None = None,
    check_out: date | None = None,
) -> RoomOut:
    avail: bool | None = None
    if check_in and check_out and check_out > check_in:
        avail = is_room_available(db, room, check_in, check_out)
    else:
        today = date.today()
        avail = is_room_available(db, room, today, today + timedelta(days=1))

    return RoomOut(
        id=room.id,
        hotel_id=room.hotel_id,
        hotel_name=room.hotel.name if room.hotel else None,
        room_number=room.room_number,
        room_type=room.room_type,
        room_category_name=room.room_category_name,
        floor=room.floor,
        capacity=room.capacity,
        base_price=room.base_price,
        amenities=room.amenities or [],
        maintenance_status=room.maintenance_status,
        notes=room.notes,
        is_available_for_dates=avail,
        created_at=room.created_at,
    )


@router.get("", response_model=list[RoomOut])
def list_rooms(
    hotel_id: int | None = Query(default=None),
    room_type: str | None = Query(default=None),
    maintenance_status: str | None = Query(default=None),
    check_in: date | None = Query(default=None),
    check_out: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    q = db.query(Room).options(joinedload(Room.hotel))
    if scoped_id is not None:
        q = q.filter(Room.hotel_id == scoped_id)
    if room_type:
        q = q.filter(Room.room_type == room_type)
    if maintenance_status:
        q = q.filter(Room.maintenance_status == maintenance_status)

    rooms = q.order_by(Room.hotel_id.asc(), Room.room_number.asc()).all()
    return [_to_room_out(db, r, check_in, check_out) for r in rooms]


@router.get("/recommendations", response_model=list[RoomRecommendationOut])
def recommend_rooms(
    check_in_date: date = Query(...),
    check_out_date: date = Query(...),
    guest_count: int = Query(default=2, ge=1, le=20),
    hotel_id: int | None = Query(default=None),
    preferred_room_type: str | None = Query(default=None),
    preferred_category: str | None = Query(default=None),
    max_adr: float | None = Query(default=None, ge=0),
    guest_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recommend available rooms matching guest count, preferences, and booking dates."""
    if check_out_date <= check_in_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="check_out_date must be strictly after check_in_date.",
        )

    scoped_id = resolve_scoped_hotel_id(current_user, hotel_id)
    guest_prefs: dict = {}
    if guest_id is not None:
        guest = db.query(Guest).filter(Guest.id == guest_id).first()
        if guest and isinstance(guest.preferences, dict):
            guest_prefs = guest.preferences
            if not preferred_room_type and guest_prefs.get("preferred_room_type"):
                preferred_room_type = str(guest_prefs["preferred_room_type"])

    q = (
        db.query(Room)
        .join(Hotel)
        .options(joinedload(Room.hotel))
        .filter(
            Hotel.operational_status == "active",
            Room.maintenance_status == "operational",
            Room.capacity >= guest_count,
        )
    )
    if scoped_id is not None:
        q = q.filter(Room.hotel_id == scoped_id)
    if max_adr is not None:
        q = q.filter(Room.base_price <= max_adr)

    candidate_rooms = q.all()
    recommendations: list[RoomRecommendationOut] = []

    desired_amenities = set(
        str(a).lower() for a in (guest_prefs.get("amenities") or []) if isinstance(a, str)
    )

    for room in candidate_rooms:
        # Strictly exclude unavailable rooms!
        if not is_room_available(db, room, check_in_date, check_out_date):
            continue

        score = 60.0
        reasons = [f"Available for {check_in_date.isoformat()} to {check_out_date.isoformat()}"]

        # Optimal capacity fit (prefer exact or +1 over oversized suite)
        cap_diff = room.capacity - guest_count
        if cap_diff == 0:
            score += 20.0
            reasons.append(f"Exact capacity fit ({room.capacity} guests)")
        elif cap_diff == 1:
            score += 14.0
            reasons.append(f"Comfortable capacity ({room.capacity} guests)")
        else:
            score += max(4.0, 12.0 - cap_diff * 2.0)
            reasons.append(f"Spacious capacity ({room.capacity} guests)")

        if preferred_room_type and room.room_type.upper() == preferred_room_type.upper():
            score += 15.0
            reasons.append(f"Matches preferred room type '{room.room_type}'")

        if preferred_category and preferred_category.lower() in room.room_category_name.lower():
            score += 10.0
            reasons.append(f"Matches category '{room.room_category_name}'")

        room_amenities = {str(a).lower() for a in (room.amenities or [])}
        matched_amenities = desired_amenities.intersection(room_amenities)
        if matched_amenities:
            score += min(10.0, 4.0 * len(matched_amenities))
            reasons.append(f"Matches guest preferences: {', '.join(sorted(matched_amenities))}")

        if max_adr and room.base_price <= max_adr * 0.85:
            score += 5.0
            reasons.append("Strong value within ADR budget")

        recommendations.append(
            RoomRecommendationOut(
                room_id=room.id,
                hotel_id=room.hotel_id,
                hotel_name=room.hotel.name,
                room_number=room.room_number,
                room_type=room.room_type,
                room_category_name=room.room_category_name,
                capacity=room.capacity,
                base_price=room.base_price,
                amenities=room.amenities or [],
                match_score=round(min(score, 100.0), 1),
                reasons=reasons,
                check_in_date=check_in_date,
                check_out_date=check_out_date,
            )
        )

    recommendations.sort(key=lambda r: (-r.match_score, r.base_price))
    return recommendations[:25]


@router.post("", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER)),
    db: Session = Depends(get_db),
):
    enforce_hotel_scope(current_user, payload.hotel_id)
    hotel = db.query(Hotel).filter(Hotel.id == payload.hotel_id).first()
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found.")

    dup = (
        db.query(Room)
        .filter(Room.hotel_id == payload.hotel_id, Room.room_number == payload.room_number.strip())
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Room {payload.room_number} already exists in {hotel.name}.",
        )

    room = Room(**payload.model_dump())
    room.room_number = room.room_number.strip()
    room.room_type = room.room_type.strip().upper()
    db.add(room)
    db.flush()
    log_audit_event(
        db,
        user_id=current_user.id,
        action="create_room",
        entity_type="room",
        entity_id=room.id,
        details={"hotel_id": room.hotel_id, "room_number": room.room_number},
    )
    db.commit()
    db.refresh(room)
    room = db.query(Room).options(joinedload(Room.hotel)).filter(Room.id == room.id).first()
    return _to_room_out(db, room)


@router.patch("/{room_id}", response_model=RoomOut)
def update_room(
    room_id: int,
    payload: RoomUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER, ROLE_HOTEL_STAFF)),
    db: Session = Depends(get_db),
):
    room = db.query(Room).options(joinedload(Room.hotel)).filter(Room.id == room_id).first()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found.")
    enforce_hotel_scope(current_user, room.hotel_id)

    updates = payload.model_dump(exclude_unset=True)
    if current_user.role.name == ROLE_HOTEL_STAFF:
        disallowed = set(updates.keys()) - {"maintenance_status", "notes"}
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hotel Staff can only update room maintenance status or notes.",
            )

    old_status = room.maintenance_status
    for k, v in updates.items():
        setattr(room, k, v)

    if "maintenance_status" in updates and updates["maintenance_status"] != old_status:
        if updates["maintenance_status"] in {"maintenance", "out_of_service"}:
            db.add(
                Alert(
                    hotel_id=room.hotel_id,
                    room_id=room.id,
                    alert_type="room_maintenance",
                    priority="medium",
                    title=f"Room {room.room_number} marked {updates['maintenance_status'].replace('_', ' ')}",
                    message=f"{room.hotel.name} room {room.room_number} ({room.room_category_name}) is unavailable for booking assignment.",
                )
            )

    log_audit_event(
        db,
        user_id=current_user.id,
        action="update_room",
        entity_type="room",
        entity_id=room.id,
        details=updates,
    )
    db.commit()
    db.refresh(room)
    return _to_room_out(db, room)


@router.delete("/{room_id}")
def delete_room(
    room_id: int,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER)),
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(Room.id == room_id).first()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found.")
    enforce_hotel_scope(current_user, room.hotel_id)

    active = (
        db.query(func.count(Booking.id))
        .filter(Booking.room_id == room_id, Booking.status.in_(ACTIVE_OCCUPANCY_STATUSES))
        .scalar()
        or 0
    )
    if active > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete room with active or upcoming bookings.",
        )

    num = room.room_number
    db.delete(room)
    log_audit_event(
        db,
        user_id=current_user.id,
        action="delete_room",
        entity_type="room",
        entity_id=room_id,
        details={"room_number": num},
    )
    db.commit()
    return {"message": f"Room {num} deleted."}
