import asyncio
import json
from contextlib import contextmanager
from datetime import timezone
from ipaddress import IPv4Address
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.main import api, app
from app.auth import get_current_user
from app.db.models import UserRow
from app.models import DeviceCreate, DeviceStatus, DeviceType
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def unit_of_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    database.Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    try:
        yield contextmanager(database.get_session)
    finally:
        engine.dispose()


def device(
    device_id: str = "RTR-101",
    device_type: DeviceType = "router",
    status: DeviceStatus = "online",
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Test device",
        device_type=device_type,
        ip_address=IPv4Address("192.168.10.1"),
        status=status,
    )


def test_create_read_update_and_persistence_across_sessions(unit_of_work) -> None:
    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.register(device()).status == "online"

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").ip_address == IPv4Address("192.168.10.1")
        assert len(service.list()) == 1
        assert service.update_status("RTR-101", "offline").status == "offline"

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "offline"
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == "RTR-101"
        assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)


def test_summary_and_repeated_offline_update(unit_of_work) -> None:
    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device())
        service.register(device("SW-102", "switch"))
        service.register(device("RTR-103"))
        service.update_status("RTR-101", "offline")
        service.update_status("RTR-101", "offline")

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device_summary().model_dump() == {
            "total_devices": 3,
            "online_count": 2,
            "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        assert len(service.list_alerts()) == 1


def test_initial_offline_registration_has_no_alert(unit_of_work) -> None:
    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device(status="offline"))
        service.update_status("RTR-101", "offline")
    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "offline"
        assert service.list_alerts() == []


def test_duplicate_and_missing_errors(unit_of_work) -> None:
    with unit_of_work() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device())
    with pytest.raises(DeviceAlreadyExistsError):
        with unit_of_work() as session:
            DeviceService(SQLAlchemyDeviceRepository(session)).register(device())
    with pytest.raises(DeviceNotFoundError):
        with unit_of_work() as session:
            DeviceService(SQLAlchemyDeviceRepository(session)).get("missing")


def test_status_and_alert_roll_back_together(unit_of_work) -> None:
    with unit_of_work() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device())

    with pytest.raises(RuntimeError, match="simulated failure"):
        with unit_of_work() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            service.update_status("RTR-101", "offline")
            session.flush()
            raise RuntimeError("simulated failure")

    with unit_of_work() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "online"
        assert service.list_alerts() == []


def test_commit_failure_returns_error_before_success_response(
    unit_of_work, monkeypatch: pytest.MonkeyPatch
) -> None:
    with unit_of_work() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device())
        engine = session.get_bind()

    class FailingCommitSession(Session):
        def commit(self) -> None:
            self.flush()
            raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(
        database, "SessionLocal", sessionmaker(bind=engine, class_=FailingCommitSession)
    )
    monkeypatch.setitem(
        api.dependency_overrides, get_current_user,
        lambda: UserRow(username="test-admin", role="admin", is_active=True),
    )
    messages = []
    body = json.dumps({"status": "offline"}).encode()

    async def request() -> None:
        sent = False

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            await asyncio.Event().wait()

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "PATCH",
            "scheme": "http",
            "path": "/devices/RTR-101/status",
            "raw_path": b"/devices/RTR-101/status",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 1234),
            "server": ("test", 80),
        }
        await app(scope, receive, send)

    with pytest.raises(RuntimeError, match="simulated commit failure"):
        asyncio.run(request())
    starts = [message for message in messages if message["type"] == "http.response.start"]
    assert len(starts) == 1
    assert starts[0]["status"] == 500

    with Session(engine) as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "online"
        assert service.list_alerts() == []
