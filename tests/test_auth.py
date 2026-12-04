from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.auth import get_current_user, require_admin
from app.db.models import UserRow
from app.main import app
from app.security import hash_password
from scripts.seed_users import seed_demo_users


def _add_user(session, username: str, role: str, password: str) -> None:
    session.add(UserRow(
        username=username,
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    ))


def test_login_missing_invalid_and_profile(database_engine) -> None:
    from app.db.database import SessionLocal

    with SessionLocal.begin() as session:
        _add_user(session, "admin", "admin", "AdminPassword123!")

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_admin, None)

    with TestClient(app) as client:
        missing = client.get("/auth/me")
        invalid = client.post("/auth/login", json={"username": "admin", "password": "wrong"})
        login = client.post("/auth/login", json={"username": "admin", "password": "AdminPassword123!"})

        assert missing.status_code == 401
        assert missing.headers["www-authenticate"] == "Bearer"
        assert invalid.status_code == 401
        assert login.status_code == 200

        token = login.json()["access_token"]
        profile = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert profile.status_code == 200
        assert profile.json() == {"username": "admin", "role": "admin"}


def test_viewer_write_is_forbidden(database_engine) -> None:
    from app.db.database import SessionLocal

    with SessionLocal.begin() as session:
        _add_user(session, "viewer", "viewer", "ViewerPassword123!")

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_admin, None)

    with TestClient(app) as client:
        login = client.post("/auth/login", json={"username": "viewer", "password": "ViewerPassword123!"})
        token = login.json()["access_token"]
        response = client.post(
            "/devices",
            headers={"Authorization": f"Bearer {token}"},
            json={"name": "Forbidden", "device_type": "router", "ip_address": "192.0.2.100"},
        )

    assert response.status_code == 403


def test_demo_user_seed_is_idempotent(database_engine, monkeypatch) -> None:
    from app.db.database import SessionLocal

    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "AdminPassword123!")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "ViewerPassword123!")

    with SessionLocal.begin() as session:
        first_inserted, first_skipped = seed_demo_users(session)
    with SessionLocal.begin() as session:
        second_inserted, second_skipped = seed_demo_users(session)

    assert (first_inserted, first_skipped) == (2, 0)
    assert (second_inserted, second_skipped) == (0, 2)
