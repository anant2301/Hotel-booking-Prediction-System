"""CLI utilities for initializing roles, creating admins, syncing ML metadata, and seeding operational data.

Usage (from backend/):
    .venv/Scripts/python.exe -m app.cli init-roles
    .venv/Scripts/python.exe -m app.cli create-admin --email admin@staysense.ai --name "Alex Rivera" --password "<secret>"
    .venv/Scripts/python.exe -m app.cli seed-demo --admin-password "<secret>"
"""

from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database import SessionLocal
from app.models.booking import Booking, BookingStatusHistory
from app.models.guest import Guest
from app.models.hotel import Hotel, Room
from app.models.ml_ops import Alert, ModelVersion, Prediction, PreventionRecommendation, SystemSetting
from app.models.user import Role, User
from app.services.ml_service import (
    assess_noshow_risk,
    build_prevention_recommendations,
    load_model_metadata,
    predict_cancellation_single,
)

DEFAULT_ROLES = [
    ("super_admin", "Super Admin", "Full platform, user management, hotel, ML, and reporting access."),
    ("hotel_manager", "Hotel Manager", "Manages assigned hotel operations, rooms, bookings, analytics, and reports."),
    ("hotel_staff", "Hotel Staff", "Handles front-desk bookings, guest check-in/out, and assigned operational tasks."),
    ("data_analyst", "Data Analyst", "Accesses ML prediction tools, batch scoring, model evaluation, and BI analytics."),
]


def ensure_roles(db: Session) -> dict[str, Role]:
    role_map: dict[str, Role] = {}
    for name, display, desc in DEFAULT_ROLES:
        role = db.query(Role).filter(Role.name == name).first()
        if role is None:
            role = Role(name=name, display_name=display, description=desc)
            db.add(role)
            db.flush()
        role_map[name] = role
    return role_map


def sync_model_versions(db: Session) -> None:
    meta = load_model_metadata()
    canc = meta["cancellation_model"]
    existing = (
        db.query(ModelVersion)
        .filter(ModelVersion.target_name == "is_canceled", ModelVersion.version == canc["version"])
        .first()
    )
    if existing is None:
        db.add(
            ModelVersion(
                model_name="StaySense Cancellation Predictor",
                target_name="is_canceled",
                algorithm=canc["selected_algorithm"],
                version=canc["version"],
                is_active=True,
                metrics=canc["holdout_metrics"],
                feature_importances=canc["global_feature_importance"],
                artifact_path="app/ml/artifacts/cancellation_pipeline.joblib",
            )
        )

    ns = meta["noshow_model"]
    ns_existing = (
        db.query(ModelVersion)
        .filter(ModelVersion.target_name == "is_noshow", ModelVersion.version == ns["version"])
        .first()
    )
    if ns_existing is None:
        db.add(
            ModelVersion(
                model_name="StaySense No-Show Indicator",
                target_name="is_noshow",
                algorithm=ns["selected_algorithm"],
                version=ns["version"],
                is_active=True,
                metrics=ns["holdout_metrics"],
                feature_importances=[],
                artifact_path="app/ml/artifacts/model_metadata.json",
            )
        )

    if db.query(SystemSetting).filter(SystemSetting.key == "risk_thresholds").first() is None:
        db.add(
            SystemSetting(
                key="risk_thresholds",
                value=canc["risk_thresholds"],
                description="Configurable probability thresholds for Low, Medium, and High cancellation risk.",
            )
        )


def create_admin_user(db: Session, *, email: str, full_name: str, password: str) -> User:
    roles = ensure_roles(db)
    email_norm = email.lower().strip()
    user = db.query(User).filter(User.email == email_norm).first()
    if user is None:
        user = User(
            email=email_norm,
            full_name=full_name.strip(),
            hashed_password=hash_password(password),
            role_id=roles["super_admin"].id,
            is_active=True,
        )
        db.add(user)
    else:
        user.full_name = full_name.strip()
        user.hashed_password = hash_password(password)
        user.role_id = roles["super_admin"].id
        user.is_active = True
    sync_model_versions(db)
    db.commit()
    db.refresh(user)
    return user


def seed_operational_demo(db: Session, *, admin_password: str, staff_password: str) -> None:
    """Seed realistic hotels, physical room inventory, guests, and live operational bookings."""
    roles = ensure_roles(db)
    sync_model_versions(db)

    # 1. Hotels matching dataset property categories
    hotels_spec = [
        {
            "name": "Lisbon Central City Hotel",
            "category": "City Hotel",
            "location": "Avenida da Liberdade 180",
            "city": "Lisbon",
            "country": "PRT",
            "contact_email": "ops@lisboncentral.staysense.local",
            "contact_phone": "+351 21 555 0101",
            "total_room_capacity": 24,
        },
        {
            "name": "Algarve Coast Resort Hotel",
            "category": "Resort Hotel",
            "location": "Estrada da Praia 42, Albufeira",
            "city": "Albufeira",
            "country": "PRT",
            "contact_email": "concierge@algarvecoast.staysense.local",
            "contact_phone": "+351 28 555 0202",
            "total_room_capacity": 20,
        },
    ]

    hotels: list[Hotel] = []
    for spec in hotels_spec:
        h = db.query(Hotel).filter(Hotel.name == spec["name"]).first()
        if h is None:
            h = Hotel(**spec)
            db.add(h)
            db.flush()
        hotels.append(h)

    # 2. Users for all 4 RBAC roles
    users_spec = [
        ("admin@staysense.ai", "Clara Mendes (Super Admin)", admin_password, "super_admin", None),
        ("manager@staysense.ai", "Henrique Silva (City Manager)", staff_password, "hotel_manager", hotels[0].id),
        ("staff@staysense.ai", "Sofia Costa (Front Desk)", staff_password, "hotel_staff", hotels[0].id),
        ("analyst@staysense.ai", "Marco Ferreira (Data Analyst)", staff_password, "data_analyst", None),
    ]
    admin_user = None
    for email, name, pwd, role_name, hid in users_spec:
        u = db.query(User).filter(User.email == email).first()
        if u is None:
            u = User(
                email=email,
                full_name=name,
                hashed_password=hash_password(pwd),
                role_id=roles[role_name].id,
                assigned_hotel_id=hid,
                is_active=True,
            )
            db.add(u)
            db.flush()
        if role_name == "super_admin":
            admin_user = u

    # 3. Physical Room Inventory
    room_templates = [
        ("101", "A", "Standard Double", 1, 2, 105.0, ["Wi-Fi", "Desk", "Rain Shower"]),
        ("102", "A", "Standard Double", 1, 2, 108.0, ["Wi-Fi", "Desk", "City View"]),
        ("103", "A", "Standard Twin", 1, 2, 110.0, ["Wi-Fi", "Twin Beds"]),
        ("201", "D", "Deluxe King", 2, 3, 145.0, ["Wi-Fi", "Balcony", "Espresso Machine"]),
        ("202", "D", "Deluxe King", 2, 3, 150.0, ["Wi-Fi", "Balcony", "Workspace"]),
        ("301", "E", "Executive Corner", 3, 3, 185.0, ["Wi-Fi", "Lounge Access", "King Bed"]),
        ("302", "F", "Family Suite", 3, 4, 225.0, ["Wi-Fi", "Sofa Bed", "Kitchenette"]),
        ("401", "G", "Signature Suite", 4, 4, 290.0, ["Wi-Fi", "Terrace", "Bathtub", "Lounge Access"]),
    ]
    hotel_rooms: dict[int, list[Room]] = {h.id: [] for h in hotels}
    for h in hotels:
        for num, rtype, cname, floor, cap, price, amen in room_templates:
            adj_price = price if h.category == "City Hotel" else round(price * 1.15, 2)
            r = db.query(Room).filter(Room.hotel_id == h.id, Room.room_number == num).first()
            if r is None:
                r = Room(
                    hotel_id=h.id,
                    room_number=num,
                    room_type=rtype,
                    room_category_name=cname,
                    floor=floor,
                    capacity=cap,
                    base_price=adj_price,
                    amenities=amen,
                    maintenance_status="maintenance" if (h.id == hotels[0].id and num == "103") else "operational",
                )
                db.add(r)
                db.flush()
            hotel_rooms[h.id].append(r)

    # 4. Guests
    guests_spec = [
        ("Diogo Almeida", "diogo.almeida@example.com", "+351 912 340 111", "PRT", True, 0, 4, {"preferred_room_type": "D", "amenities": ["Balcony"]}),
        ("Eleanor Vance", "eleanor.vance@example.co.uk", "+44 7700 900123", "GBR", False, 1, 0, {"preferred_room_type": "A", "amenities": ["Wi-Fi"]}),
        ("Camille Laurent", "camille.laurent@example.fr", "+33 6 12 34 56 78", "FRA", True, 0, 2, {"preferred_room_type": "E", "amenities": ["Lounge Access"]}),
        ("Lukas Weber", "lukas.weber@example.de", "+49 151 23456789", "DEU", False, 0, 1, {"preferred_room_type": "D", "amenities": ["Workspace"]}),
        ("Mateo Fernandez", "mateo.fernandez@example.es", "+34 612 345 678", "ESP", False, 2, 0, {"preferred_room_type": "A", "amenities": []}),
        ("Hannah Abbott", "hannah.abbott@example.com", "+1 415 555 0199", "USA", False, 0, 0, {"preferred_room_type": "F", "amenities": ["Kitchenette"]}),
    ]
    guests: list[Guest] = []
    for name, email, phone, country, rep, prev_c, prev_ok, prefs in guests_spec:
        g = db.query(Guest).filter(Guest.email == email).first()
        if g is None:
            g = Guest(
                full_name=name,
                email=email,
                phone=phone,
                country=country,
                is_repeated_guest=rep,
                previous_cancellations=prev_c,
                previous_bookings_not_canceled=prev_ok,
                preferences=prefs,
            )
            db.add(g)
            db.flush()
        guests.append(g)

    # 5. Operational Bookings across lifecycle states if none exist yet
    if db.query(Booking).count() == 0:
        today = date.today()
        mv = db.query(ModelVersion).filter(ModelVersion.target_name == "is_canceled", ModelVersion.is_active.is_(True)).first()
        sample_bookings = [
            # Active checked-in stay
            (hotels[0], hotel_rooms[hotels[0].id][0], guests[0], "checked_in", today - timedelta(days=1), today + timedelta(days=2), 14, 2, 0, 0, "BB", "Direct", "Direct", "A", "No Deposit", "Transient", 105.0, 1, 2),
            # Upcoming confirmed low-risk
            (hotels[0], hotel_rooms[hotels[0].id][3], guests[2], "confirmed", today + timedelta(days=1), today + timedelta(days=4), 22, 2, 0, 0, "BB", "Corporate", "Corporate", "D", "No Deposit", "Transient", 145.0, 1, 2),
            # Upcoming pending high-risk (long lead, prior cancellation, no deposit, online TA)
            (hotels[0], hotel_rooms[hotels[0].id][1], guests[1], "pending", today + timedelta(days=2), today + timedelta(days=5), 145, 2, 0, 0, "BB", "Online TA", "TA/TO", "A", "No Deposit", "Transient", 132.0, 0, 0),
            # Upcoming confirmed high-risk
            (hotels[0], None, guests[4], "confirmed", today + timedelta(days=5), today + timedelta(days=8), 185, 2, 0, 0, "BB", "Online TA", "TA/TO", "A", "No Deposit", "Transient", 140.0, 0, 0),
            # Resort hotel confirmed stay
            (hotels[1], hotel_rooms[hotels[1].id][5], guests[5], "confirmed", today + timedelta(days=3), today + timedelta(days=7), 45, 2, 1, 0, "HB", "Direct", "Direct", "F", "No Deposit", "Transient", 258.0, 1, 1),
            # Completed past stay
            (hotels[0], hotel_rooms[hotels[0].id][4], guests[3], "completed", today - timedelta(days=8), today - timedelta(days=5), 19, 2, 0, 0, "BB", "Direct", "Direct", "D", "No Deposit", "Transient", 150.0, 0, 1),
            # Cancelled past booking
            (hotels[1], None, guests[4], "cancelled", today - timedelta(days=4), today - timedelta(days=1), 160, 2, 0, 0, "BB", "Online TA", "TA/TO", "A", "No Deposit", "Transient", 175.0, 0, 0),
            # No-show past booking
            (hotels[0], None, guests[1], "no_show", today - timedelta(days=3), today - timedelta(days=1), 90, 1, 0, 0, "BB", "Online TA", "TA/TO", "A", "No Deposit", "Transient", 118.0, 0, 0),
        ]

        for idx, (h, r, g, st, arr, dep, lead, ad, ch, ba, meal, seg, chan, rtype, dep_t, ctype, adr, park, reqs) in enumerate(sample_bookings, start=1):
            total_nights = max(1, (dep - arr).days)
            wknd = sum(1 for d in range(total_nights) if (arr + timedelta(days=d)).weekday() in (4, 5))
            wk = total_nights - wknd
            payload = {
                "hotel": h.category,
                "lead_time": lead,
                "arrival_date_month": arr.strftime("%B"),
                "arrival_date_week_number": int(arr.isocalendar().week),
                "arrival_date_day_of_month": arr.day,
                "stays_in_weekend_nights": wknd,
                "stays_in_week_nights": wk,
                "adults": ad,
                "children": ch,
                "babies": ba,
                "meal": meal,
                "country": g.country,
                "market_segment": seg,
                "distribution_channel": chan,
                "is_repeated_guest": 1 if g.is_repeated_guest else 0,
                "previous_cancellations": g.previous_cancellations,
                "previous_bookings_not_canceled": g.previous_bookings_not_canceled,
                "reserved_room_type": rtype,
                "deposit_type": dep_t,
                "customer_type": ctype,
                "adr": adr,
                "required_car_parking_spaces": park,
                "total_of_special_requests": reqs,
                "booking_changes": 0,
                "days_in_waiting_list": 0,
            }
            canc_res = predict_cancellation_single(payload)
            ns_res = assess_noshow_risk(payload)
            now = datetime.now(timezone.utc)
            b = Booking(
                booking_reference=f"SS-DEMO-{100 + idx}",
                hotel_id=h.id,
                room_id=r.id if r else None,
                guest_id=g.id,
                status=st,
                arrival_date=arr,
                departure_date=dep,
                lead_time=lead,
                stays_in_weekend_nights=wknd,
                stays_in_week_nights=wk,
                adults=ad,
                children=ch,
                babies=ba,
                meal=meal,
                market_segment=seg,
                distribution_channel=chan,
                reserved_room_type=rtype,
                deposit_type=dep_t,
                customer_type=ctype,
                adr=adr,
                estimated_total_revenue=round(adr * total_nights, 2),
                required_car_parking_spaces=park,
                total_of_special_requests=reqs,
                cancellation_probability=canc_res["cancellation_probability"],
                risk_level=canc_res["risk_level"],
                noshow_probability=ns_res["noshow_probability"],
                noshow_risk_level=ns_res["risk_level"],
                confirmed_at=now if st in {"confirmed", "checked_in", "completed"} else None,
                checked_in_at=now if st in {"checked_in", "completed"} else None,
                checked_out_at=now if st == "completed" else None,
                cancelled_at=now if st == "cancelled" else None,
                no_show_at=now if st == "no_show" else None,
                created_by_id=admin_user.id if admin_user else None,
            )
            db.add(b)
            db.flush()
            db.add(
                BookingStatusHistory(
                    booking_id=b.id,
                    from_status=None,
                    to_status=st,
                    reason="Seeded operational record",
                    changed_by_id=admin_user.id if admin_user else None,
                )
            )
            db.add(
                Prediction(
                    booking_id=b.id,
                    model_version_id=mv.id if mv else None,
                    prediction_type="cancellation",
                    probability=canc_res["cancellation_probability"],
                    predicted_outcome=canc_res["predicted_outcome"],
                    risk_level=canc_res["risk_level"],
                    input_payload=payload,
                    explanation=canc_res["explanation"],
                    recommended_action=canc_res["recommended_action"],
                    created_by_id=admin_user.id if admin_user else None,
                )
            )
            if st in {"pending", "confirmed"}:
                for rec in build_prevention_recommendations(payload, canc_res["cancellation_probability"], canc_res["risk_level"]):
                    db.add(
                        PreventionRecommendation(
                            booking_id=b.id,
                            hotel_id=h.id,
                            risk_score=canc_res["cancellation_probability"],
                            action_type=rec["action_type"],
                            title=rec["title"],
                            rationale=rec["rationale"],
                            status="pending",
                        )
                    )
                if canc_res["risk_level"] == "high":
                    db.add(
                        Alert(
                            hotel_id=h.id,
                            booking_id=b.id,
                            alert_type="high_cancellation_risk",
                            priority="high",
                            title=f"High Cancellation Risk: {b.booking_reference}",
                            message=f"{g.full_name} arriving {arr.isoformat()} scored {canc_res['cancellation_percentage']:.1f}% risk.",
                        )
                    )
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="StaySense AI management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-roles", help="Initialize default RBAC roles and sync ML models.")

    ca = sub.add_parser("create-admin", help="Create or update the initial Super Admin account.")
    ca.add_argument("--email", required=True)
    ca.add_argument("--name", required=True)
    ca.add_argument("--password", default=os.getenv("ADMIN_PASSWORD"))

    sd = sub.add_parser("seed-demo", help="Seed sample hotels, rooms, guests, bookings, and demo accounts.")
    sd.add_argument("--admin-password", default=os.getenv("SEED_ADMIN_PASSWORD"))
    sd.add_argument("--staff-password", default=os.getenv("SEED_STAFF_PASSWORD"))

    args = parser.parse_args()
    db = SessionLocal()
    try:
        if args.command == "init-roles":
            ensure_roles(db)
            sync_model_versions(db)
            db.commit()
            print("Roles and ML model metadata synced.")
        elif args.command == "create-admin":
            if not args.password or len(args.password) < 8:
                raise SystemExit("Provide --password (min 8 chars) or set ADMIN_PASSWORD env var.")
            u = create_admin_user(db, email=args.email, full_name=args.name, password=args.password)
            print(f"Super Admin ready: {u.email} (id={u.id})")
        elif args.command == "seed-demo":
            if not args.admin_password or not args.staff_password:
                raise SystemExit("Provide --admin-password and --staff-password (or SEED_ADMIN_PASSWORD / SEED_STAFF_PASSWORD).")
            seed_operational_demo(db, admin_password=args.admin_password, staff_password=args.staff_password)
            print("Operational demo data seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
