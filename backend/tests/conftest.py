"""Pytest fixtures for StaySense AI backend integration tests."""

from __future__ import annotations

import os
from pathlib import Path

# Set test environment variables before importing app modules
TEST_DB_PATH = Path(__file__).resolve().parent / "test_staysense.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "pytest_ephemeral_test_secret_key_for_ci_only_32bytes"

import pytest
from fastapi.testclient import TestClient

from app.cli import seed_operational_demo
from app.database import Base, SessionLocal, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_operational_demo(
            db,
            admin_password="TestAdminPassword!1",
            staff_password="TestStaffPassword!1",
        )
    finally:
        db.close()
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def get_auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
