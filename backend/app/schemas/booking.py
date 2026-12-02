"""Booking and booking lifecycle schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookingCreate(BaseModel):
    hotel_id: int
    room_id: int | None = None
    guest_id: int
    arrival_date: date
    departure_date: date
    lead_time: int | None = Field(default=None, ge=0)
    adults: int = Field(default=2, ge=0, le=20)
    children: int = Field(default=0, ge=0, le=20)
    babies: int = Field(default=0, ge=0, le=10)
    meal: str = Field(default="BB", max_length=20)
    market_segment: str = Field(default="Online TA", max_length=40)
    distribution_channel: str = Field(default="TA/TO", max_length=40)
    reserved_room_type: str = Field(default="A", max_length=10)
    deposit_type: str = Field(default="No Deposit", max_length=30)
    customer_type: str = Field(default="Transient", max_length=40)
    adr: float = Field(ge=0.0, le=10000.0)
    required_car_parking_spaces: int = Field(default=0, ge=0, le=10)
    total_of_special_requests: int = Field(default=0, ge=0, le=10)
    booking_changes: int = Field(default=0, ge=0, le=50)
    days_in_waiting_list: int = Field(default=0, ge=0, le=500)
    special_notes: str | None = None
    auto_confirm: bool = False

    @model_validator(mode="after")
    def validate_booking_dates_and_guests(self) -> "BookingCreate":
        if self.departure_date <= self.arrival_date:
            raise ValueError("departure_date must be strictly after arrival_date.")
        if self.adults + self.children + self.babies < 1:
            raise ValueError("Booking must include at least one adult, child, or baby.")
        return self


class BookingUpdate(BaseModel):
    room_id: int | None = None
    arrival_date: date | None = None
    departure_date: date | None = None
    adults: int | None = Field(default=None, ge=0, le=20)
    children: int | None = Field(default=None, ge=0, le=20)
    babies: int | None = Field(default=None, ge=0, le=10)
    meal: str | None = Field(default=None, max_length=20)
    market_segment: str | None = Field(default=None, max_length=40)
    distribution_channel: str | None = Field(default=None, max_length=40)
    reserved_room_type: str | None = Field(default=None, max_length=10)
    deposit_type: str | None = Field(default=None, max_length=30)
    customer_type: str | None = Field(default=None, max_length=40)
    adr: float | None = Field(default=None, ge=0.0, le=10000.0)
    required_car_parking_spaces: int | None = Field(default=None, ge=0, le=10)
    total_of_special_requests: int | None = Field(default=None, ge=0, le=10)
    special_notes: str | None = None


class BookingStatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: str | None
    to_status: str
    reason: str | None
    changed_by_id: int | None
    changed_at: datetime


class BookingStatusActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_reference: str
    hotel_id: int
    hotel_name: str | None = None
    room_id: int | None
    room_number: str | None = None
    guest_id: int
    guest_name: str | None = None
    guest_email: str | None = None
    status: str
    arrival_date: date
    departure_date: date
    lead_time: int
    stays_in_weekend_nights: int
    stays_in_week_nights: int
    adults: int
    children: int
    babies: int
    meal: str
    market_segment: str
    distribution_channel: str
    reserved_room_type: str
    deposit_type: str
    customer_type: str
    adr: float
    estimated_total_revenue: float
    required_car_parking_spaces: int
    total_of_special_requests: int
    booking_changes: int
    days_in_waiting_list: int
    cancellation_probability: float | None
    risk_level: str | None
    noshow_probability: float | None
    noshow_risk_level: str | None
    special_notes: str | None
    confirmed_at: datetime | None
    checked_in_at: datetime | None
    checked_out_at: datetime | None
    cancelled_at: datetime | None
    no_show_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BookingDetailOut(BookingOut):
    status_history: list[BookingStatusHistoryOut] = Field(default_factory=list)
