"""Comprehensive Stage 3-6 API, ML, RBAC, Lifecycle, Forecasting, and Reporting tests."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pandas as pd

from tests.conftest import get_auth_headers


def test_authentication_and_protected_routes(client):
    # Unauthenticated request rejected
    assert client.get("/api/v1/hotels").status_code == 401
    # Bad credentials rejected
    bad = client.post("/api/v1/auth/login", json={"email": "admin@staysense.ai", "password": "wrongpassword"})
    assert bad.status_code == 401

    headers = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"]["name"] == "super_admin"


def test_rbac_and_hotel_scoping(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")
    manager_h = get_auth_headers(client, "manager@staysense.ai", "TestStaffPassword!1")
    staff_h = get_auth_headers(client, "staff@staysense.ai", "TestStaffPassword!1")
    analyst_h = get_auth_headers(client, "analyst@staysense.ai", "TestStaffPassword!1")

    # Manager is scoped to hotel 1 only; cannot see hotel 2
    mgr_hotels = client.get("/api/v1/hotels", headers=manager_h).json()
    assert len(mgr_hotels) == 1
    assert mgr_hotels[0]["id"] == 1
    assert client.get("/api/v1/hotels/2", headers=manager_h).status_code == 403

    # Staff cannot create hotels or access /users
    assert client.get("/api/v1/users", headers=staff_h).status_code == 403
    assert client.post(
        "/api/v1/hotels",
        headers=staff_h,
        json={
            "name": "Unauthorized Hotel",
            "category": "City Hotel",
            "location": "123 St",
            "city": "Porto",
            "country": "PRT",
            "total_room_capacity": 10,
        },
    ).status_code == 403

    # Data analyst cannot access guest PII list, but can run predictions & view model eval
    assert client.get("/api/v1/guests", headers=analyst_h).status_code == 403
    assert client.get("/api/v1/models/evaluation", headers=analyst_h).status_code == 200

    # Admin can view users and audit logs
    assert client.get("/api/v1/users", headers=admin_h).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=admin_h).status_code == 200


def test_booking_lifecycle_and_room_availability(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")

    # Create a guest
    guest_resp = client.post(
        "/api/v1/guests",
        headers=admin_h,
        json={
            "full_name": "Test Lifecycle Guest",
            "email": "lifecycle.guest@example.com",
            "country": "PRT",
        },
    )
    assert guest_resp.status_code == 201
    guest_id = guest_resp.json()["id"]

    # Pick an operational room from hotel 1
    rooms = client.get("/api/v1/rooms?hotel_id=1", headers=admin_h).json()
    avail_room = next(r for r in rooms if r["maintenance_status"] == "operational" and r["room_number"] == "202")

    arr = (date.today() + timedelta(days=20)).isoformat()
    dep = (date.today() + timedelta(days=23)).isoformat()

    # Create pending booking assigned to room 202
    create_resp = client.post(
        "/api/v1/bookings",
        headers=admin_h,
        json={
            "hotel_id": 1,
            "room_id": avail_room["id"],
            "guest_id": guest_id,
            "arrival_date": arr,
            "departure_date": dep,
            "adults": 2,
            "children": 0,
            "babies": 0,
            "adr": 150.0,
            "deposit_type": "No Deposit",
            "market_segment": "Direct",
            "distribution_channel": "Direct",
            "reserved_room_type": avail_room["room_type"],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    b = create_resp.json()
    assert b["status"] == "pending"
    assert b["cancellation_probability"] is not None

    # Double-booking same room for overlapping dates must fail with 409
    overlap_resp = client.post(
        "/api/v1/bookings",
        headers=admin_h,
        json={
            "hotel_id": 1,
            "room_id": avail_room["id"],
            "guest_id": guest_id,
            "arrival_date": arr,
            "departure_date": dep,
            "adults": 1,
            "adr": 150.0,
        },
    )
    assert overlap_resp.status_code == 409

    # Smart room recommendations must NOT recommend room 202 for those dates
    recs = client.get(
        f"/api/v1/rooms/recommendations?check_in_date={arr}&check_out_date={dep}&guest_count=2&hotel_id=1",
        headers=admin_h,
    ).json()
    assert all(r["room_id"] != avail_room["id"] for r in recs)

    # Cannot check-in directly from pending
    assert client.post(f"/api/v1/bookings/{b['id']}/check-in", headers=admin_h).status_code == 400

    # Confirm -> Check-in -> Check-out
    c_resp = client.post(f"/api/v1/bookings/{b['id']}/confirm", headers=admin_h)
    assert c_resp.status_code == 200 and c_resp.json()["status"] == "confirmed"

    ci_resp = client.post(f"/api/v1/bookings/{b['id']}/check-in", headers=admin_h)
    assert ci_resp.status_code == 200 and ci_resp.json()["status"] == "checked_in"

    co_resp = client.post(f"/api/v1/bookings/{b['id']}/check-out", headers=admin_h)
    assert co_resp.status_code == 200 and co_resp.json()["status"] == "completed"
    assert len(co_resp.json()["status_history"]) == 4


def test_single_and_batch_prediction_consistency_and_validation(client):
    analyst_h = get_auth_headers(client, "analyst@staysense.ai", "TestStaffPassword!1")

    sample = {
        "hotel": "City Hotel",
        "lead_time": 120,
        "arrival_date_month": "August",
        "arrival_date_week_number": 33,
        "arrival_date_day_of_month": 15,
        "stays_in_weekend_nights": 1,
        "stays_in_week_nights": 3,
        "adults": 2,
        "children": 0,
        "babies": 0,
        "meal": "BB",
        "country": "PRT",
        "market_segment": "Online TA",
        "distribution_channel": "TA/TO",
        "is_repeated_guest": 0,
        "previous_cancellations": 1,
        "previous_bookings_not_canceled": 0,
        "reserved_room_type": "A",
        "deposit_type": "No Deposit",
        "customer_type": "Transient",
        "adr": 145.0,
        "required_car_parking_spaces": 0,
        "total_of_special_requests": 0,
    }

    single_resp = client.post("/api/v1/predictions/cancellation", headers=analyst_h, json=sample)
    assert single_resp.status_code == 200, single_resp.text
    single_data = single_resp.json()
    assert 0.0 <= single_data["cancellation_probability"] <= 1.0
    assert len(single_data["explanation"]["top_factors"]) > 0

    # Batch prediction with 1 valid row (exact same input) + 1 invalid row
    bad_row = {**sample, "hotel": "Unknown Motel", "adr": -50}
    csv_buf = io.StringIO()
    pd.DataFrame([sample, bad_row]).to_csv(csv_buf, index=False)
    batch_resp = client.post(
        "/api/v1/predictions/batch",
        headers=analyst_h,
        files={"file": ("test_batch.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
    )
    assert batch_resp.status_code == 200, batch_resp.text
    bdata = batch_resp.json()
    assert bdata["total_rows_uploaded"] == 2
    assert bdata["valid_rows_processed"] == 1
    assert bdata["invalid_rows_count"] == 1
    # Exact single vs batch consistency!
    assert bdata["results"][0]["cancellation_probability"] == single_data["cancellation_probability"]

    # Missing required columns must fail with 422
    invalid_csv = io.StringIO("hotel,lead_time\nCity Hotel,10\n")
    missing_resp = client.post(
        "/api/v1/predictions/batch",
        headers=analyst_h,
        files={"file": ("bad.csv", invalid_csv.getvalue().encode("utf-8"), "text/csv")},
    )
    assert missing_resp.status_code == 422

    # No-Show assessment must transparently disclose rule-based indicator mode
    ns_resp = client.post("/api/v1/predictions/noshow", headers=analyst_h, json=sample)
    assert ns_resp.status_code == 200
    assert ns_resp.json()["mode"] == "rule_based_indicator"


def test_bi_analytics_and_reports_generation(client):
    admin_h = get_auth_headers(client, "admin@staysense.ai", "TestAdminPassword!1")

    dash = client.get("/api/v1/analytics/dashboard", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_bookings"] > 0

    occ = client.get("/api/v1/analytics/occupancy?horizon_days=14", headers=admin_h)
    assert occ.status_code == 200
    assert len(occ.json()["daily_trend"]) == 29  # 14 hist + today + 14 forecast

    rev = client.get("/api/v1/analytics/revenue", headers=admin_h)
    assert rev.status_code == 200
    assert "ADR is not treated as confirmed collected payment" in rev.json()["disclaimer"]

    seas = client.get("/api/v1/analytics/seasonal-demand", headers=admin_h)
    assert seas.status_code == 200
    assert len(seas.json()["historical_dataset"]["monthly_seasonality"]) == 24

    # Test ReportLab PDF and Pandas CSV export
    pdf_resp = client.get("/api/v1/reports/model_evaluation?format=pdf", headers=admin_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    csv_resp = client.get("/api/v1/reports/booking_summaries?format=csv", headers=admin_h)
    assert csv_resp.status_code == 200
    assert "Reference" in csv_resp.text
