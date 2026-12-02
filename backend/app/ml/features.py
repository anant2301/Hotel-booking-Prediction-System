"""Shared feature engineering and preprocessing utilities for StaySense AI.

Used identically in training, single-booking prediction, operational booking
scoring, and batch CSV prediction to eliminate train-serving skew.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

MONTH_TO_NUM = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}

MONTH_TO_SEASON = {
    "December": "Winter",
    "January": "Winter",
    "February": "Winter",
    "March": "Spring",
    "April": "Spring",
    "May": "Spring",
    "June": "Summer",
    "July": "Summer",
    "August": "Summer",
    "September": "Autumn",
    "October": "Autumn",
    "November": "Autumn",
}

REQUIRED_INPUT_COLUMNS = [
    "hotel",
    "lead_time",
    "arrival_date_month",
    "arrival_date_week_number",
    "arrival_date_day_of_month",
    "stays_in_weekend_nights",
    "stays_in_week_nights",
    "adults",
    "children",
    "babies",
    "meal",
    "market_segment",
    "distribution_channel",
    "is_repeated_guest",
    "previous_cancellations",
    "previous_bookings_not_canceled",
    "reserved_room_type",
    "deposit_type",
    "customer_type",
    "adr",
    "required_car_parking_spaces",
    "total_of_special_requests",
]

OPTIONAL_INPUT_DEFAULTS: dict[str, Any] = {
    "country": "Unknown",
    "booking_changes": 0,
    "days_in_waiting_list": 0,
    "agent": np.nan,
    "company": np.nan,
}

NUMERIC_FEATURES = [
    "lead_time",
    "lead_time_log",
    "arrival_date_week_number",
    "arrival_date_day_of_month",
    "arrival_month_sin",
    "arrival_month_cos",
    "stays_in_weekend_nights",
    "stays_in_week_nights",
    "total_nights",
    "weekend_night_ratio",
    "adults",
    "children",
    "babies",
    "total_guests",
    "is_repeated_guest",
    "previous_cancellations",
    "previous_bookings_not_canceled",
    "prev_cancel_ratio",
    "booking_changes",
    "days_in_waiting_list",
    "adr_clean",
    "adr_per_person",
    "adr_total_stay",
    "required_car_parking_spaces",
    "total_of_special_requests",
    "has_agent",
    "has_company",
]

CATEGORICAL_FEATURES = [
    "hotel",
    "arrival_date_month",
    "arrival_season",
    "meal",
    "country_grouped",
    "market_segment",
    "distribution_channel",
    "reserved_room_type",
    "deposit_type",
    "customer_type",
]

FEATURE_DISPLAY_NAMES = {
    "lead_time": "Lead Time (Days)",
    "lead_time_log": "Log Lead Time",
    "arrival_date_week_number": "Arrival Week Number",
    "arrival_date_day_of_month": "Arrival Day of Month",
    "arrival_month_sin": "Arrival Month (Seasonal Sin)",
    "arrival_month_cos": "Arrival Month (Seasonal Cos)",
    "stays_in_weekend_nights": "Weekend Nights",
    "stays_in_week_nights": "Week Nights",
    "total_nights": "Total Stay Nights",
    "weekend_night_ratio": "Weekend Share of Stay",
    "adults": "Adults Count",
    "children": "Children Count",
    "babies": "Babies Count",
    "total_guests": "Total Guests",
    "is_repeated_guest": "Repeated Guest",
    "previous_cancellations": "Previous Cancellations",
    "previous_bookings_not_canceled": "Previous Completed Bookings",
    "prev_cancel_ratio": "Historical Cancellation Ratio",
    "booking_changes": "Booking Modifications",
    "days_in_waiting_list": "Days on Waiting List",
    "adr_clean": "Average Daily Rate (ADR)",
    "adr_per_person": "ADR per Guest",
    "adr_total_stay": "Estimated Stay Total (ADR × Nights)",
    "required_car_parking_spaces": "Parking Spaces Requested",
    "total_of_special_requests": "Special Requests Count",
    "has_agent": "Booked via Travel Agent",
    "has_company": "Corporate Company Account",
    "hotel": "Hotel Category",
    "arrival_date_month": "Arrival Month",
    "arrival_season": "Arrival Season",
    "meal": "Meal Plan",
    "country_grouped": "Guest Country",
    "market_segment": "Market Segment",
    "distribution_channel": "Distribution Channel",
    "reserved_room_type": "Reserved Room Type",
    "deposit_type": "Deposit Type",
    "customer_type": "Customer Type",
}


def normalize_input_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize raw booking records into canonical columns without post-outcome fields."""
    out = df.copy()
    for col, default in OPTIONAL_INPUT_DEFAULTS.items():
        if col not in out.columns:
            out[col] = default

    numeric_input_cols = [
        "lead_time",
        "arrival_date_week_number",
        "arrival_date_day_of_month",
        "stays_in_weekend_nights",
        "stays_in_week_nights",
        "adults",
        "children",
        "babies",
        "is_repeated_guest",
        "previous_cancellations",
        "previous_bookings_not_canceled",
        "booking_changes",
        "days_in_waiting_list",
        "adr",
        "required_car_parking_spaces",
        "total_of_special_requests",
    ]
    for col in numeric_input_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0)

    str_input_cols = [
        "hotel",
        "arrival_date_month",
        "meal",
        "country",
        "market_segment",
        "distribution_channel",
        "reserved_room_type",
        "deposit_type",
        "customer_type",
    ]
    for col in str_input_cols:
        out[col] = (
            out[col]
            .fillna("Unknown")
            .astype(str)
            .str.strip()
            .replace({"": "Unknown", "nan": "Unknown", "None": "Unknown"})
        )

    return out


class BookingFeatureEngineer(BaseEstimator, TransformerMixin):
    """Leakage-free booking feature transformer fitted strictly on training data."""

    def __init__(self, top_countries: int = 15, adr_cap: float = 1000.0):
        self.top_countries = top_countries
        self.adr_cap = adr_cap

    def fit(self, X: pd.DataFrame, y: Any = None) -> "BookingFeatureEngineer":
        norm = normalize_input_dataframe(X)
        country_counts = norm["country"].value_counts()
        self.top_country_list_ = [
            c for c in country_counts.index if c != "Unknown"
        ][: self.top_countries]
        valid_adr = norm["adr"].clip(lower=0.0)
        q999 = float(valid_adr.quantile(0.999)) if len(valid_adr) else self.adr_cap
        self.learned_adr_cap_ = float(min(max(q999, 300.0), self.adr_cap))
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        norm = normalize_input_dataframe(X)

        lead_time = norm["lead_time"].clip(lower=0.0)
        weekend = norm["stays_in_weekend_nights"].clip(lower=0.0)
        week = norm["stays_in_week_nights"].clip(lower=0.0)
        total_nights = weekend + week
        adults = norm["adults"].clip(lower=0.0)
        children = norm["children"].clip(lower=0.0)
        babies = norm["babies"].clip(lower=0.0)
        total_guests = (adults + children + babies).clip(lower=1.0)

        adr_clean = norm["adr"].clip(lower=0.0, upper=getattr(self, "learned_adr_cap_", self.adr_cap))

        month_num = norm["arrival_date_month"].map(MONTH_TO_NUM).fillna(6.0)
        angle = 2.0 * np.pi * (month_num - 1.0) / 12.0

        prev_canc = norm["previous_cancellations"].clip(lower=0.0)
        prev_ok = norm["previous_bookings_not_canceled"].clip(lower=0.0)
        prev_total = (prev_canc + prev_ok).clip(lower=1.0)

        agent_num = pd.to_numeric(norm["agent"], errors="coerce").fillna(0.0)
        company_num = pd.to_numeric(norm["company"], errors="coerce").fillna(0.0)

        top_countries = set(getattr(self, "top_country_list_", []))
        country_grouped = norm["country"].where(
            norm["country"].isin(top_countries) | (norm["country"] == "Unknown"),
            "Other",
        )

        engineered = pd.DataFrame(
            {
                "lead_time": lead_time,
                "lead_time_log": np.log1p(lead_time),
                "arrival_date_week_number": norm["arrival_date_week_number"].clip(1, 53),
                "arrival_date_day_of_month": norm["arrival_date_day_of_month"].clip(1, 31),
                "arrival_month_sin": np.sin(angle),
                "arrival_month_cos": np.cos(angle),
                "stays_in_weekend_nights": weekend,
                "stays_in_week_nights": week,
                "total_nights": total_nights,
                "weekend_night_ratio": weekend / total_nights.clip(lower=1.0),
                "adults": adults,
                "children": children,
                "babies": babies,
                "total_guests": adults + children + babies,
                "is_repeated_guest": (norm["is_repeated_guest"] > 0).astype(float),
                "previous_cancellations": prev_canc,
                "previous_bookings_not_canceled": prev_ok,
                "prev_cancel_ratio": prev_canc / prev_total,
                "booking_changes": norm["booking_changes"].clip(lower=0.0),
                "days_in_waiting_list": norm["days_in_waiting_list"].clip(lower=0.0),
                "adr_clean": adr_clean,
                "adr_per_person": adr_clean / total_guests,
                "adr_total_stay": adr_clean * total_nights,
                "required_car_parking_spaces": norm["required_car_parking_spaces"].clip(lower=0.0),
                "total_of_special_requests": norm["total_of_special_requests"].clip(lower=0.0),
                "has_agent": (agent_num > 0).astype(float),
                "has_company": (company_num > 0).astype(float),
                "hotel": norm["hotel"],
                "arrival_date_month": norm["arrival_date_month"],
                "arrival_season": norm["arrival_date_month"].map(MONTH_TO_SEASON).fillna("Summer"),
                "meal": norm["meal"],
                "country_grouped": country_grouped,
                "market_segment": norm["market_segment"],
                "distribution_channel": norm["distribution_channel"],
                "reserved_room_type": norm["reserved_room_type"],
                "deposit_type": norm["deposit_type"],
                "customer_type": norm["customer_type"],
            },
            index=norm.index,
        )
        return engineered


def format_feature_name(raw_feature: str) -> str:
    """Convert transformed OneHot/Numeric feature name into readable business label."""
    if raw_feature.startswith("num__"):
        base = raw_feature[5:]
        return FEATURE_DISPLAY_NAMES.get(base, base.replace("_", " ").title())
    if raw_feature.startswith("cat__"):
        rest = raw_feature[5:]
        for cat_col in sorted(CATEGORICAL_FEATURES, key=len, reverse=True):
            prefix = f"{cat_col}_"
            if rest.startswith(prefix):
                val = rest[len(prefix):]
                label = FEATURE_DISPLAY_NAMES.get(cat_col, cat_col.replace("_", " ").title())
                return f"{label}: {val}"
        return rest.replace("_", " ").title()
    return FEATURE_DISPLAY_NAMES.get(raw_feature, raw_feature.replace("_", " ").title())
