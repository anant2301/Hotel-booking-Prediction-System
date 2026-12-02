"""Edge-case, safety, ML boundary, alerts, prevention, and full report matrix tests."""

from __future__ import annotations

import pandas as pd

from app.services.ml_service import predict_cancellation_single
from tests.conftest import get_auth_headers


def test_deletion_safety_and_booking_edits(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")

    # Cannot delete seeded hotel 1 because bookings exist
    del_h = client.delete("/api/v1/hotels/1", headers=admin_h)
    assert del_h.status_code == 409

    # Create and edit a booking, verifying booking_changes increments
    bookings = client.get("/api/v1/bookings?hotel_id=1", headers=admin_h).json()
    pending = next(b for b in bookings if b["status"] == "pending")
    old_changes = pending["booking_changes"]
    upd = client.patch(
        f"/api/v1/bookings/{pending['id']}",
        headers=admin_h,
        json={"adr": 165.0, "total_of_special_requests": 2},
    )
    assert upd.status_code == 200
    assert upd.json()["booking_changes"] == old_changes + 1
    assert upd.json()["adr"] == 165.0


def test_alerts_prevention_and_risk_thresholds(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")

    # Scan operational alerts
    scan = client.post("/api/v1/alerts/scan", headers=admin_h)
    assert scan.status_code == 200

    alerts = client.get("/api/v1/alerts", headers=admin_h).json()
    assert len(alerts) > 0
    unread = [a for a in alerts if not a["is_read"]]
    if unread:
        mr = client.patch(f"/api/v1/alerts/{unread[0]['id']}/read", headers=admin_h)
        assert mr.status_code == 200 and mr.json()["is_read"] is True

    # Prevention recommendations
    recs = client.get("/api/v1/analytics/prevention", headers=admin_h).json()
    if recs:
        ack = client.patch(
            f"/api/v1/analytics/prevention/{recs[0]['id']}",
            headers=admin_h,
            json={"status": "acknowledged"},
        )
        assert ack.status_code == 200
        assert ack.json()["status"] == "acknowledged"

    # Update configurable risk thresholds and restore defaults
    upd = client.patch(
        "/api/v1/models/risk-thresholds",
        headers=admin_h,
        json={"low_max": 0.25, "medium_max": 0.60},
    )
    assert upd.status_code == 200 and upd.json()["low_max"] == 0.25
    client.patch(
        "/api/v1/models/risk-thresholds",
        headers=admin_h,
        json={"low_max": 0.30, "medium_max": 0.65},
    )


def test_all_eight_report_exports(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")
    report_types = [
        "booking_summaries",
        "cancellation_analysis",
        "risk_analysis",
        "occupancy",
        "revenue",
        "seasonal_demand",
        "prediction_results",
        "model_evaluation",
    ]
    for rtype in report_types:
        csv_r = client.get(f"/api/v1/reports/{rtype}?format=csv", headers=admin_h)
        assert csv_r.status_code == 200, f"CSV failed for {rtype}: {csv_r.text}"
        pdf_r = client.get(f"/api/v1/reports/{rtype}?format=pdf", headers=admin_h)
        assert pdf_r.status_code == 200, f"PDF failed for {rtype}: {pdf_r.text}"
        assert pdf_r.content[:4] == b"%PDF"


def test_ml_pipeline_handles_extreme_adr_and_missing_optional():
    # Negative ADR and extreme ADR > 1000 should never crash or produce NaN
    for extreme_adr in [-6.38, 0.0, 5400.0]:
        res = predict_cancellation_single(
            {
                "hotel": "Resort Hotel",
                "lead_time": 30,
                "arrival_date_month": "July",
                "arrival_date_week_number": 28,
                "arrival_date_day_of_month": 10,
                "stays_in_weekend_nights": 1,
                "stays_in_week_nights": 2,
                "adults": 2,
                "children": 0,
                "babies": 0,
                "meal": "BB",
                "market_segment": "Direct",
                "distribution_channel": "Direct",
                "is_repeated_guest": 0,
                "previous_cancellations": 0,
                "previous_bookings_not_canceled": 0,
                "reserved_room_type": "A",
                "deposit_type": "No Deposit",
                "customer_type": "Transient",
                "adr": extreme_adr,
                "required_car_parking_spaces": 0,
                "total_of_special_requests": 0,
            }
        )
        assert 0.0 <= res["cancellation_probability"] <= 1.0
        assert not pd.isna(res["cancellation_probability"])
