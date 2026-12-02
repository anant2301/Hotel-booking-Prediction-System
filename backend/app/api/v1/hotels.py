"""Hotel management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import (
    ROLE_HOTEL_MANAGER,
    ROLE_SUPER_ADMIN,
    enforce_hotel_scope,
    get_current_user,
    require_roles,
    resolve_scoped_hotel_id,
)
from app.database import get_db
from app.models.booking import Booking
from app.models.hotel import Hotel, Room
from app.models.user import User
from app.schemas.hotel import HotelCreate, HotelOut, HotelUpdate
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/hotels", tags=["Hotels"])


def _to_hotel_out(db: Session, hotel: Hotel) -> HotelOut:
    rooms_count = db.query(func.count(Room.id)).filter(Room.hotel_id == hotel.id).scalar() or 0
    active_bookings = (
        db.query(func.count(Booking.id))
        .filter(Booking.hotel_id == hotel.id, Booking.status.in_(["pending", "confirmed", "checked_in"]))
        .scalar()
        or 0
    )
    return HotelOut(
        id=hotel.id,
        name=hotel.name,
        category=hotel.category,
        location=hotel.location,
        city=hotel.city,
        country=hotel.country,
        contact_email=hotel.contact_email,
        contact_phone=hotel.contact_phone,
        total_room_capacity=hotel.total_room_capacity,
        operational_status=hotel.operational_status,
        configured_rooms_count=int(rooms_count),
        active_bookings_count=int(active_bookings),
        created_at=hotel.created_at,
        updated_at=hotel.updated_at,
    )


@router.get("", response_model=list[HotelOut])
def list_hotels(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_id = resolve_scoped_hotel_id(current_user, None)
    q = db.query(Hotel)
    if scoped_id is not None:
        q = q.filter(Hotel.id == scoped_id)
    hotels = q.order_by(Hotel.id.asc()).all()
    return [_to_hotel_out(db, h) for h in hotels]


@router.post("", response_model=HotelOut, status_code=status.HTTP_201_CREATED)
def create_hotel(
    payload: HotelCreate,
    admin: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    if db.query(Hotel).filter(Hotel.name == payload.name.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A hotel with this name already exists.")

    hotel = Hotel(**payload.model_dump())
    hotel.name = hotel.name.strip()
    db.add(hotel)
    db.flush()
    log_audit_event(
        db,
        user_id=admin.id,
        action="create_hotel",
        entity_type="hotel",
        entity_id=hotel.id,
        details={"name": hotel.name, "category": hotel.category},
    )
    db.commit()
    db.refresh(hotel)
    return _to_hotel_out(db, hotel)


@router.get("/{hotel_id}", response_model=HotelOut)
def get_hotel(
    hotel_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_hotel_scope(current_user, hotel_id)
    hotel = db.query(Hotel).filter(Hotel.id == hotel_id).first()
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found.")
    return _to_hotel_out(db, hotel)


@router.patch("/{hotel_id}", response_model=HotelOut)
def update_hotel(
    hotel_id: int,
    payload: HotelUpdate,
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HOTEL_MANAGER)),
    db: Session = Depends(get_db),
):
    enforce_hotel_scope(current_user, hotel_id)
    hotel = db.query(Hotel).filter(Hotel.id == hotel_id).first()
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        existing = db.query(Hotel).filter(Hotel.name == updates["name"].strip(), Hotel.id != hotel_id).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Hotel name already in use.")
        updates["name"] = updates["name"].strip()

    for k, v in updates.items():
        setattr(hotel, k, v)

    log_audit_event(
        db,
        user_id=current_user.id,
        action="update_hotel",
        entity_type="hotel",
        entity_id=hotel.id,
        details=updates,
    )
    db.commit()
    db.refresh(hotel)
    return _to_hotel_out(db, hotel)


@router.delete("/{hotel_id}", status_code=status.HTTP_200_OK)
def delete_hotel(
    hotel_id: int,
    admin: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    hotel = db.query(Hotel).filter(Hotel.id == hotel_id).first()
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel not found.")

    bookings_count = db.query(func.count(Booking.id)).filter(Booking.hotel_id == hotel_id).scalar() or 0
    if bookings_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete hotel with existing booking records. Set operational_status to 'inactive' instead.",
        )

    hotel_name = hotel.name
    db.delete(hotel)
    log_audit_event(
        db,
        user_id=admin.id,
        action="delete_hotel",
        entity_type="hotel",
        entity_id=hotel_id,
        details={"name": hotel_name},
    )
    db.commit()
    return {"message": f"Hotel '{hotel_name}' deleted."}
