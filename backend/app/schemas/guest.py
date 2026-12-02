"""Guest schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class GuestCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    country: str = Field(default="PRT", min_length=2, max_length=20)
    is_repeated_guest: bool = False
    previous_cancellations: int = Field(default=0, ge=0)
    previous_bookings_not_canceled: int = Field(default=0, ge=0)
    preferences: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class GuestUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    country: str | None = Field(default=None, min_length=2, max_length=20)
    is_repeated_guest: bool | None = None
    previous_cancellations: int | None = Field(default=None, ge=0)
    previous_bookings_not_canceled: int | None = Field(default=None, ge=0)
    preferences: dict[str, Any] | None = None
    notes: str | None = None


class GuestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone: str | None
    country: str
    is_repeated_guest: bool
    previous_cancellations: int
    previous_bookings_not_canceled: int
    preferences: dict[str, Any]
    notes: str | None
    total_operational_bookings: int = 0
    created_at: datetime
    updated_at: datetime
