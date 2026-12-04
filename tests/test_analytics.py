from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.main import app


def test_empty_analytics(database_engine) -> None:
    with TestClient(app) as client:
        response = client.get("/analytics/devices")

    assert response.status_code == 200
    assert response.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "by_device_type": [
            {"device_type": "router", "total": 0, "online": 0, "offline": 0},
            {"device_type": "switch", "total": 0, "online": 0, "offline": 0},
            {"device_type": "server", "total": 0, "online": 0, "offline": 0},
        ],
        "total_alerts": 0,
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_analytics_groups_repeated_and_latest_alerts(database_engine) -> None:
    with Session(database_engine) as session:
        router = DeviceRow(device_id=UUID("00000000-0000-0000-0000-000000000201"), name="RTR-201", device_type="router", ip_address="192.168.60.11", status="offline")
        switch = DeviceRow(device_id=UUID("00000000-0000-0000-0000-000000000202"), name="RTR-202", device_type="switch", ip_address="10.20.60.21", status="online")
        session.add_all([router, switch])
        session.flush()
        now = datetime.now(timezone.utc)
        session.add_all([
            AlertRow(device_id=router.device_id, message="DEMO alert one", timestamp=now - timedelta(minutes=2)),
            AlertRow(device_id=router.device_id, message="DEMO alert two", timestamp=now),
            AlertRow(device_id=switch.device_id, message="DEMO alert three", timestamp=now - timedelta(minutes=1)),
        ])
        session.commit()

    with TestClient(app) as client:
        response = client.get("/analytics/devices")

    assert response.status_code == 200
    body = response.json()
    assert body["total_devices"] == 2
    assert body["online_count"] == 1
    assert body["offline_count"] == 1
    assert body["total_alerts"] == 3
    assert body["repeated_alert_devices"][0]["alert_count"] == 2
    assert body["latest_alerts"][0]["message"] == "DEMO alert two"
