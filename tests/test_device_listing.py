from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, get_session
from app.main import api, app
from app.auth import get_current_user
from app.db.models import UserRow


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'device-listing.db'}",
        connect_args={"check_same_thread": False},
    )
    test_session_factory = sessionmaker(bind=test_engine)

    def override_get_session() -> Iterator[Session]:
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    api.state.database_engine = test_engine
    api.dependency_overrides[get_session] = override_get_session
    api.dependency_overrides[get_current_user] = lambda: UserRow(username="test-admin", role="admin", is_active=True)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        api.dependency_overrides.clear()
        del api.state.database_engine
        test_engine.dispose()


def _register(
    client: TestClient,
    device_id: str,
    name: str,
    device_type: str = "router",
    status: str = "online",
) -> None:
    response = client.post(
        "/devices",
        json={
            "device_id": device_id,
            "name": name,
            "device_type": device_type,
            "ip_address": "192.168.10.1",
            "status": status,
        },
    )
    assert response.status_code == 201


def test_device_list_filters_and_paginates_in_sorted_order(
    client: TestClient,
) -> None:
    _register(client, "RTR-Z", "Cisco Router", status="online")
    _register(client, "RTR-B", "Branch Router", status="offline")
    _register(client, "SW-A", "Cisco Switch", "switch")
    _register(client, "SRV-M", "Monitoring Server", "server", "offline")

    assert [item["device_id"] for item in client.get("/devices").json()] == [
        "RTR-B",
        "RTR-Z",
        "SRV-M",
        "SW-A",
    ]
    assert [
        item["device_id"] for item in client.get("/devices?status=offline").json()
    ] == ["RTR-B", "SRV-M"]
    assert [
        item["device_id"]
        for item in client.get("/devices?device_type=router").json()
    ] == ["RTR-B", "RTR-Z"]
    assert [
        item["device_id"] for item in client.get("/devices?search=cIsCo").json()
    ] == ["RTR-Z", "SW-A"]
    assert [
        item["device_id"]
        for item in client.get("/devices?limit=2&offset=1").json()
    ] == ["RTR-Z", "SRV-M"]


def test_offset_without_limit_uses_default_page_size(client: TestClient) -> None:
    for index in range(23):
        _register(client, f"DEV-{index:02d}", f"Device {index:02d}")

    all_devices = client.get("/devices").json()
    page = client.get("/devices?offset=2").json()
    assert len(all_devices) == 23
    assert len(page) == 20
    assert page[0]["device_id"] == "DEV-02"
    assert page[-1]["device_id"] == "DEV-21"
    assert len(client.get("/devices?limit=5").json()) == 5


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_invalid_pagination_returns_422(client: TestClient, query: str) -> None:
    response = client.get(f"/devices?{query}")

    assert response.status_code == 422


def test_registration_persists_and_duplicate_returns_useful_error(
    client: TestClient,
) -> None:
    payload = {
        "device_id": "RTR-106",
        "name": "Chennai-Edge-Router",
        "device_type": "router",
        "ip_address": "192.168.80.10",
    }
    response = client.post(
        "/devices", json=payload, headers={"X-Request-ID": "lab-register-106"}
    )
    assert response.status_code == 201
    assert response.headers["x-request-id"] == "lab-register-106"
    expected = {**payload, "status": "online"}
    assert response.json() == expected
    assert client.get("/devices/RTR-106").json() == expected
    assert client.get("/devices").json() == [expected]

    duplicate = client.post("/devices", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device RTR-106 already exists."}
    assert len(client.get("/devices").json()) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("device_id", ""),
        ("device_id", "   "),
        ("name", ""),
        ("name", "   "),
        ("device_type", "firewall"),
        ("ip_address", "999.1.1.1"),
        ("status", "unknown"),
    ],
)
def test_registration_validation_returns_422_without_saving(
    client: TestClient, field: str, value: str
) -> None:
    payload = {
        "device_id": "RTR-INVALID",
        "name": "Test Router",
        "device_type": "router",
        "ip_address": "192.168.80.10",
        "status": "online",
    }
    payload[field] = value
    response = client.post("/devices", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert client.get("/devices").json() == []


def test_combined_filters_and_no_match_preserve_list_response(
    client: TestClient,
) -> None:
    _register(client, "RTR-A", "Chennai Online Router")
    _register(client, "RTR-B", "Chennai Offline Router", status="offline")
    _register(client, "SW-C", "Chennai Switch", device_type="switch")
    _register(client, "RTR-D", "Delhi Router")

    response = client.get(
        "/devices?search=Chennai&status=online&device_type=router",
        headers={"X-Request-ID": "lab-filter-106"},
    )
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "lab-filter-106"
    assert [item["device_id"] for item in response.json()] == ["RTR-A"]
    assert client.get("/devices?search=NoSuchDevice").json() == []