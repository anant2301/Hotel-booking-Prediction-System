"""Booking and BookingStatusHistory ORM models."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("adults + children + babies >= 1", name="ck_booking_at_least_one_guest"),
        CheckConstraint("adr >= 0", name="ck_booking_adr_nonneg"),
        CheckConstraint("departure_date >= arrival_date", name="ck_booking_valid_dates"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    booking_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="RESTRICT"), nullable=False, index=True)
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True, index=True
    )
    guest_id: Mapped[int] = mapped_column(ForeignKey("guests.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Lifecycle: pending -> confirmed -> checked_in -> completed; cancelled and no_show are separate outcomes
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)

    arrival_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    departure_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    lead_time: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stays_in_weekend_nights: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stays_in_week_nights: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    adults: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    children: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    babies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    meal: Mapped[str] = mapped_column(String(20), default="BB", nullable=False)
    market_segment: Mapped[str] = mapped_column(String(40), default="Online TA", nullable=False)
    distribution_channel: Mapped[str] = mapped_column(String(40), default="TA/TO", nullable=False)
    reserved_room_type: Mapped[str] = mapped_column(String(10), default="A", nullable=False)
    deposit_type: Mapped[str] = mapped_column(String(30), default="No Deposit", nullable=False)
    customer_type: Mapped[str] = mapped_column(String(40), default="Transient", nullable=False)

    adr: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_total_revenue: Mapped[float] = mapped_column(Float, nullable=False)
    required_car_parking_spaces: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_of_special_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    booking_changes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    days_in_waiting_list: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Latest ML prediction scores attached to this booking
    cancellation_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)  # low | medium | high
    noshow_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    noshow_risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True)

    special_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    hotel = relationship("Hotel", back_populates="bookings")
    room = relationship("Room", back_populates="bookings")
    guest = relationship("Guest", back_populates="bookings")
    status_history: Mapped[list["BookingStatusHistory"]] = relationship(
        "BookingStatusHistory", back_populates="booking", cascade="all, delete-orphan"
    )
    predictions = relationship("Prediction", back_populates="booking")
    prevention_recommendations = relationship(
        "PreventionRecommendation", back_populates="booking", cascade="all, delete-orphan"
    )


class BookingStatusHistory(Base):
    __tablename__ = "booking_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    booking: Mapped["Booking"] = relationship("Booking", back_populates="status_history")
