from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
import io
import logging
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.database import get_session
from app.db.models import UserRow
from app.main import api, app
from app.security import create_access_token, hash_password, verify_password
from scripts.seed_users import seed_users


@pytest.fixture(scope="module")
def hashes():
    return hash_password("test-admin-password"), hash_password("test-viewer-password")


@pytest.fixture
def auth_client(tmp_path: Path, hashes) -> Iterator:
    engine = create_engine(f"sqlite:///{tmp_path / 'auth.db'}", connect_args={"check_same_thread": False})
    factory = sessionmaker(bind=engine)
    def override() -> Iterator[Session]:
        with factory.begin() as session:
            yield session

    api.state.database_engine = engine
    api.dependency_overrides[get_session] = override
    try:
        with TestClient(app) as client:
            with factory.begin() as session:
                session.add_all([
                    UserRow(username="admin", hashed_password=hashes[0], role="admin", is_active=True),
                    UserRow(username="viewer", hashed_password=hashes[1], role="viewer", is_active=True),
                ])
            yield client, factory
    finally:
        api.dependency_overrides.clear()
        del api.state.database_engine
        engine.dispose()


def headers(client: TestClient, username: str) -> dict:
    response = client.post("/auth/login", json={"username": username, "password": f"test-{username}-password"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_login_profile_and_invalid_credentials(auth_client) -> None:
    client, _ = auth_client
    viewer = headers(client, "viewer")
    assert client.get("/auth/me", headers=viewer).json() == {
        "username": "viewer", "role": "viewer", "is_active": True,
    }
    for username, password in [("admin", "wrong"), ("missing", "wrong")]:
        response = client.post("/auth/login", json={"username": username, "password": password})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json() == {"detail": "Invalid credentials or token."}
    response = client.post("/auth/login", json={"username": "admin", "password": "x" * 1025})
    assert response.status_code == 422 and "x" * 100 not in response.text


@pytest.mark.parametrize("path", ["/devices", "/devices/summary", "/devices/nope", "/devices/nope/probe", "/alerts", "/analytics/devices", "/auth/me"])
def test_protected_reads_require_token(auth_client, path) -> None:
    response = auth_client[0].get(path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_admin_and_viewer_permissions(auth_client) -> None:
    client, _ = auth_client
    admin = headers(client, "admin")
    viewer = headers(client, "viewer")
    device = {"device_id": "test-1", "name": "Test", "device_type": "router", "ip_address": "192.0.2.1"}
    assert client.post("/devices", json=device).status_code == 401
    assert client.patch("/devices/test-1/status", json={"status": "offline"}).status_code == 401
    assert client.post("/devices", json=device, headers=viewer).status_code == 403
    assert client.post("/devices", json=device, headers=admin).status_code == 201
    for path in ("/devices", "/devices/summary", "/devices/test-1", "/devices/test-1/probe", "/alerts", "/analytics/devices"):
        assert client.get(path, headers=viewer).status_code == 200
    assert client.patch("/devices/test-1/status", json={"status": "offline"}, headers=viewer).status_code == 403
    assert client.patch("/devices/test-1/status", json={"status": "offline"}, headers=admin).status_code == 200
    assert len(client.get("/alerts", headers=viewer).json()) == 1
    assert client.post("/devices", json={**device, "ip_address": "bad"}, headers=admin).status_code == 422


def test_invalid_expired_tampered_inactive_and_deleted_users(auth_client) -> None:
    client, factory = auth_client
    now = datetime.now(timezone.utc)
    expired = jwt.encode({"sub": "viewer", "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    missing_iat = jwt.encode({"sub": "viewer", "exp": now + timedelta(minutes=5)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    tampered = jwt.encode({"sub": "viewer", "iat": now, "exp": now + timedelta(minutes=5)}, "incorrect-signing-key-with-at-least-32-bytes", algorithm=JWT_ALGORITHM)
    for token in ("bad", expired, missing_iat, tampered):
        assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    token = create_access_token("viewer")
    with factory.begin() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
        user.is_active = False
    assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert client.post("/auth/login", json={"username": "viewer", "password": "test-viewer-password"}).status_code == 401
    with factory.begin() as session:
        session.delete(session.scalar(select(UserRow).where(UserRow.username == "viewer")))
    assert client.get("/devices", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_security_headers_and_cors(auth_client) -> None:
    client, _ = auth_client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options("/devices", headers={"Origin": origin, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"})
        assert response.status_code == 200 and response.headers["access-control-allow-origin"] == origin
    response = client.options("/devices", headers={"Origin": "https://example.invalid", "Access-Control-Request-Method": "GET"})
    assert response.status_code == 400


def test_login_and_authorization_logs_exclude_secrets(auth_client) -> None:
    client, _ = auth_client
    handler = next(h for h in logging.getLogger("netpulse").handlers if getattr(h, "_netpulse_json_handler", False))
    stream = io.StringIO()
    original = handler.setStream(stream)
    try:
        response = client.post("/auth/login", json={"username": "admin", "password": "test-admin-password"})
        token = response.json()["access_token"]
        client.get("/devices", headers={"Authorization": f"Bearer {token}"})
        client.post("/auth/login", json={"username": "admin", "password": "incorrect-private-password"})
        logs = stream.getvalue()
    finally:
        handler.setStream(original)
        stream.close()
    assert "request_completed" in logs
    assert "test-admin-password" not in logs
    assert "incorrect-private-password" not in logs
    assert token not in logs


def test_seed_idempotency_constraints_and_safe_hashes(auth_client) -> None:
    _, factory = auth_client
    assert not verify_password("password", "malformed")
    with factory.begin() as session:
        assert seed_users(session, "new-admin-password", "new-viewer-password") == (0, 2)
        assert verify_password("test-admin-password", session.scalar(select(UserRow).where(UserRow.username == "admin")).hashed_password)
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(UserRow(username="admin", role="admin", hashed_password="unused", is_active=True))
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(UserRow(username="invalid", role="owner", hashed_password="unused", is_active=True))
    with factory.begin() as session:
        session.query(UserRow).delete()
    with factory.begin() as session:
        assert seed_users(session, "new-admin-password", "new-viewer-password") == (2, 0)
    with factory.begin() as session:
        assert {(u.username, u.role, u.is_active) for u in session.scalars(select(UserRow))} == {
            ("admin", "admin", True), ("viewer", "viewer", True),
        }
        assert seed_users(session, "new-admin-password", "new-viewer-password") == (0, 2)
    with pytest.raises(ValueError):
        with factory.begin() as session:
            seed_users(session, "short", "new-viewer-password")
