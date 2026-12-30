"""Pytest fixtures configuring an isolated SQLite database and FastAPI TestClient."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.mkdtemp(prefix="careerforge_test_")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test.db'}"
os.environ["STORAGE_DIR"] = str(Path(_TMP_DIR) / "private_storage")
os.environ["EXPOSE_DEV_TOKENS"] = "true"
os.environ["AI_PROVIDER"] = "mock"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "200"
os.environ["SANDBOX_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import User, UserProfile
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine
from app.main import app


@pytest.fixture(scope="function")
def db_session():
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter.reset()
    with SessionLocal() as db:
        seed_database(db)
        yield db


@pytest.fixture(scope="function")
def client(db_session):
    with TestClient(app) as c:
        yield c


def create_user(client: TestClient, name: str, email: str, password: str = "StrongPass!2026") -> dict:
    r = client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 202, r.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    data = login.json()
    return {
        "user": data["user"],
        "token": data["access_token"],
        "csrf": data["csrf_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def create_admin(db_session, client: TestClient, email: str = "admin@careerforge.example", password: str = "AdminStrong!2026") -> dict:
    admin = User(
        name="Admin User",
        email=email,
        password_hash=hash_password(password),
        role="admin",
        email_verified=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, degree="Admin"))
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    data = login.json()
    return {
        "user": data["user"],
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }
