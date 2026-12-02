"""Hotel and Room schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class HotelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category: Literal["City Hotel", "Resort Hotel"]
    location: str = Field(min_length=2, max_length=200)
    city: str = Field(min_length=2, max_length=100)
    country: str = Field(min_length=2, max_length=100)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=50)
    total_room_capacity: int = Field(ge=1, le=5000)
    operational_status: Literal["active", "maintenance", "inactive"] = "active"


class HotelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    category: Literal["City Hotel", "Resort Hotel"] | None = None
    location: str | None = Field(default=None, min_length=2, max_length=200)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    country: str | None = Field(default=None, min_length=2, max_length=100)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=50)
    total_room_capacity: int | None = Field(default=None, ge=1, le=5000)
    operational_status: Literal["active", "maintenance", "inactive"] | None = None


class HotelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    location: str
    city: str
    country: str
    contact_email: str | None
    contact_phone: str | None
    total_room_capacity: int
    operational_status: str
    configured_rooms_count: int = 0
    active_bookings_count: int = 0
    created_at: datetime
    updated_at: datetime


class RoomCreate(BaseModel):
    hotel_id: int
    room_number: str = Field(min_length=1, max_length=30)
    room_type: str = Field(min_length=1, max_length=10)
    room_category_name: str = Field(min_length=2, max_length=80)
    floor: int = Field(default=1, ge=0, le=150)
    capacity: int = Field(default=2, ge=1, le=20)
    base_price: float = Field(ge=0.0, le=10000.0)
    amenities: list[str] = Field(default_factory=list)
    maintenance_status: Literal["operational", "maintenance", "out_of_service"] = "operational"
    notes: str | None = Field(default=None, max_length=255)


class RoomUpdate(BaseModel):
    room_number: str | None = Field(default=None, min_length=1, max_length=30)
    room_type: str | None = Field(default=None, min_length=1, max_length=10)
    room_category_name: str | None = Field(default=None, min_length=2, max_length=80)
    floor: int | None = Field(default=None, ge=0, le=150)
    capacity: int | None = Field(default=None, ge=1, le=20)
    base_price: float | None = Field(default=None, ge=0.0, le=10000.0)
    amenities: list[str] | None = None
    maintenance_status: Literal["operational", "maintenance", "out_of_service"] | None = None
    notes: str | None = Field(default=None, max_length=255)


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hotel_id: int
    hotel_name: str | None = None
    room_number: str
    room_type: str
    room_category_name: str
    floor: int
    capacity: int
    base_price: float
    amenities: list[str]
    maintenance_status: str
    notes: str | None
    is_available_for_dates: bool | None = None
    created_at: datetime


class RoomRecommendationOut(BaseModel):
    room_id: int
    hotel_id: int
    hotel_name: str
    room_number: str
    room_type: str
    room_category_name: str
    capacity: int
    base_price: float
    amenities: list[str]
    match_score: float
    reasons: list[str]
    check_in_date: date
    check_out_date: date
