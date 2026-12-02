"""ML prediction, batch CSV, explainability, and ops schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PredictionInput(BaseModel):
    hotel: Literal["City Hotel", "Resort Hotel"] = "City Hotel"
    lead_time: int = Field(ge=0, le=1000)
    arrival_date_month: Literal[
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ] = "July"
    arrival_date_week_number: int = Field(ge=1, le=53, default=28)
    arrival_date_day_of_month: int = Field(ge=1, le=31, default=15)
    stays_in_weekend_nights: int = Field(ge=0, le=60, default=1)
    stays_in_week_nights: int = Field(ge=0, le=120, default=2)
    adults: int = Field(ge=0, le=55, default=2)
    children: float = Field(ge=0, le=20, default=0)
    babies: int = Field(ge=0, le=20, default=0)
    meal: str = Field(default="BB", max_length=20)
    country: str = Field(default="PRT", max_length=20)
    market_segment: str = Field(default="Online TA", max_length=40)
    distribution_channel: str = Field(default="TA/TO", max_length=40)
    is_repeated_guest: int = Field(ge=0, le=1, default=0)
    previous_cancellations: int = Field(ge=0, le=50, default=0)
    previous_bookings_not_canceled: int = Field(ge=0, le=100, default=0)
    reserved_room_type: str = Field(default="A", max_length=10)
    deposit_type: str = Field(default="No Deposit", max_length=30)
    customer_type: str = Field(default="Transient", max_length=40)
    adr: float = Field(ge=0.0, le=10000.0, default=110.0)
    required_car_parking_spaces: int = Field(ge=0, le=10, default=0)
    total_of_special_requests: int = Field(ge=0, le=10, default=0)
    booking_changes: int = Field(ge=0, le=50, default=0)
    days_in_waiting_list: int = Field(ge=0, le=500, default=0)
    agent: float | None = Field(default=None)
    company: float | None = Field(default=None)
    booking_id: int | None = None

    @model_validator(mode="after")
    def validate_guests(self) -> "PredictionInput":
        if self.adults + self.children + self.babies < 1:
            raise ValueError("At least one guest (adults, children, or babies) is required.")
        return self


class PredictionFactor(BaseModel):
    feature: str
    label: str
    contribution: float
    direction: Literal["increases_risk", "decreases_risk"]


class ExplanationDetail(BaseModel):
    method: str
    top_factors: list[PredictionFactor]
    positive_contributions: list[PredictionFactor]
    negative_contributions: list[PredictionFactor]


class PredictionResponse(BaseModel):
    id: int | None = None
    prediction_type: str = "cancellation"
    cancellation_probability: float
    cancellation_percentage: float
    predicted_outcome: Literal["Likely to Cancel", "Likely to Check-In"]
    risk_level: Literal["low", "medium", "high"]
    recommended_action: str
    explanation: ExplanationDetail
    model_algorithm: str
    model_version: str
    risk_thresholds: dict[str, float]
    created_at: datetime | None = None


class NoShowPredictionResponse(BaseModel):
    id: int | None = None
    prediction_type: str = "no_show"
    mode: str
    noshow_probability: float
    noshow_percentage: float
    predicted_outcome: str
    risk_level: Literal["low", "medium", "high"]
    decision_threshold: float
    recommended_action: str
    explanation: ExplanationDetail | None = None
    model_algorithm: str
    model_limitations: str


class BatchRowResult(BaseModel):
    row_index: int
    hotel: str
    arrival_date_month: str
    lead_time: int
    adr: float
    deposit_type: str
    cancellation_probability: float
    predicted_outcome: str
    risk_level: str
    recommended_action: str
    top_factor: str | None = None


class BatchPredictionResponse(BaseModel):
    batch_id: str
    total_rows_uploaded: int
    valid_rows_processed: int
    invalid_rows_count: int
    validation_errors: list[dict[str, Any]]
    summary: dict[str, Any]
    results: list[BatchRowResult]
    csv_download_token: str


class RiskThresholdsUpdate(BaseModel):
    low_max: float = Field(gt=0.05, lt=0.60)
    medium_max: float = Field(gt=0.20, lt=0.95)

    @model_validator(mode="after")
    def check_order(self) -> "RiskThresholdsUpdate":
        if self.low_max >= self.medium_max:
            raise ValueError("low_max must be strictly less than medium_max.")
        return self


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hotel_id: int | None
    booking_id: int | None
    room_id: int | None
    alert_type: str
    priority: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class PreventionRecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    hotel_id: int
    booking_reference: str | None = None
    guest_name: str | None = None
    arrival_date: str | None = None
    risk_score: float
    action_type: str
    title: str
    rationale: str
    status: str
    actioned_by_id: int | None
    actioned_at: datetime | None
    created_at: datetime


class PreventionStatusUpdate(BaseModel):
    status: Literal["acknowledged", "applied", "dismissed"]
