from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import get_session
from app.db.models import AlertRow, DeviceRow
from app.main import api, app
from app.auth import get_current_user
from app.db.models import UserRow
from scripts.seed_demo_alerts import DEMO_MESSAGES, backup_database, cleanup_alerts, seed_alerts


@pytest.fixture
def database(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'analytics.db'}",
        connect_args={"check_same_thread": False},
    )
    factory = sessionmaker(bind=engine)
    def override() -> Iterator[Session]:
        with factory.begin() as session:
            yield session

    api.state.database_engine = engine
    api.dependency_overrides[get_session] = override
    api.dependency_overrides[get_current_user] = lambda: UserRow(username="test-admin", role="admin", is_active=True)
    try:
        with TestClient(app) as client:
            yield client, factory, tmp_path / "analytics.db"
    finally:
        api.dependency_overrides.clear()
        del api.state.database_engine
        engine.dispose()


def test_empty_analytics(database) -> None:
    client, _, _ = database
    response = client.get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "analytics-test"
    data = response.json()
    assert (data["total_devices"], data["online_count"], data["offline_count"], data["total_alerts"]) == (0, 0, 0, 0)
    assert all(row["online"] == row["offline"] == 0 for row in data["by_type"])
    assert data["alerts_per_device"] == data["repeated_alert_devices"] == data["latest_alerts"] == []


def test_analytics_group_join_having_and_latest(database) -> None:
    client, factory, _ = database
    with factory.begin() as session:
        session.add_all([
            DeviceRow(device_id="a", name="A", device_type="router", status="online", ip_address="192.0.2.1"),
            DeviceRow(device_id="b", name="B", device_type="switch", status="offline", ip_address="192.0.2.2"),
            DeviceRow(device_id="c", name="C", device_type="router", status="offline", ip_address="192.0.2.3"),
        ])
        session.add_all([
            AlertRow(device_id="a", message="old", timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc)),
            AlertRow(device_id="a", message="new", timestamp=datetime(2024, 1, 2, tzinfo=timezone.utc)),
            AlertRow(device_id="a", message="tie", timestamp=datetime(2024, 1, 2, tzinfo=timezone.utc)),
            AlertRow(device_id="b", message="single", timestamp=datetime(2024, 1, 3, tzinfo=timezone.utc)),
            AlertRow(device_id="missing", message="orphan", timestamp=datetime(2024, 1, 4, tzinfo=timezone.utc)),
        ])
    data = client.get("/analytics/devices").json()
    assert (data["total_devices"], data["online_count"], data["offline_count"], data["total_alerts"]) == (3, 1, 2, 5)
    assert data["by_type"] == [
        {"device_type": "router", "online": 1, "offline": 1},
        {"device_type": "switch", "online": 0, "offline": 1},
        {"device_type": "server", "online": 0, "offline": 0},
    ]
    assert [row["alert_count"] for row in data["alerts_per_device"]] == [3, 1, 0]
    assert data["repeated_alert_devices"] == [{"device_id": "a", "name": "A", "alert_count": 3}]
    assert [row["message"] for row in data["latest_alerts"]] == ["single", "tie"]
    assert all(row["timestamp"].endswith("Z") for row in data["latest_alerts"])


def test_seed_backup_repeat_and_cleanup_preserve_data(database) -> None:
    client, factory, path = database
    with factory.begin() as session:
        for i in range(3):
            session.add(DeviceRow(device_id=str(i), name=f"Device {i}", device_type="router", status="online", ip_address="192.0.2.1"))
        session.add(AlertRow(device_id="0", message="real", timestamp=datetime.now(timezone.utc)))
    backup = backup_database(path)
    with factory.begin() as session:
        ids, skipped = seed_alerts(session)
        assert len(ids) == 4 and skipped == 0
    with factory.begin() as session:
        assert seed_alerts(session) == ([], 4)
    data = client.get("/analytics/devices").json()
    assert data["total_alerts"] == 5
    assert data["repeated_alert_devices"][0]["alert_count"] == 3
    with factory.begin() as session:
        assert cleanup_alerts(session) == 4
        assert [row.message for row in session.scalars(select(AlertRow)).all()] == ["real"]
        assert len(session.scalars(select(DeviceRow)).all()) == 3
    backup_engine = create_engine(f"sqlite:///{backup}")
    try:
        with Session(backup_engine) as session:
            assert [row.message for row in session.scalars(select(AlertRow)).all()] == ["real"]
            assert not any(row.message in DEMO_MESSAGES for row in session.scalars(select(AlertRow)).all())
    finally:
        backup_engine.dispose()
