from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import (
    Column, DateTime, Integer, MetaData, String, Table, Uuid, create_engine,
    inspect, select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.main as application_module
from app.db import database
from app.db.database import Base, SessionDependency
from app.db.migrations import migrate_legacy_device_ids
from app.db.models import AlertRow, DeviceRow
from app.device_ids import parse_device_id
from app.main import app
from app.models import AlertResponse, DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


def test_app_uses_isolated_database(database_engine: Engine, tmp_path: Path) -> None:
    assert database_engine.url.database is not None
    assert Path(database_engine.url.database).parent == tmp_path
    assert application_module.engine is database_engine
    assert database.SessionLocal.kw["bind"] is database_engine
    assert set(inspect(database_engine).get_table_names()) == {"devices", "alerts", "users"}
    with TestClient(app) as client:
        assert client.get("/devices").json() == []


@pytest.mark.parametrize("outcome", ["success", "request_error", "commit_error"])
def test_session_dependency_transaction_lifecycle(monkeypatch, outcome) -> None:
    session = MagicMock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    dependency = database.get_session()
    assert next(dependency) is session

    if outcome == "request_error":
        with pytest.raises(RuntimeError, match="request failed"):
            dependency.throw(RuntimeError("request failed"))
        session.commit.assert_not_called()
        session.rollback.assert_called_once()
    elif outcome == "commit_error":
        session.commit.side_effect = RuntimeError("commit failed")
        with pytest.raises(RuntimeError, match="commit failed"):
            next(dependency)
        session.commit.assert_called_once()
        session.rollback.assert_called_once()
    else:
        with pytest.raises(StopIteration):
            next(dependency)
        session.commit.assert_called_once()
        session.rollback.assert_not_called()

    session.close.assert_called_once()


def test_startup_creates_tables(monkeypatch, tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'startup.db'}")
    monkeypatch.setattr("app.main.engine", engine)

    with TestClient(app):
        inspector = inspect(engine)
        assert set(inspector.get_table_names()) == {"devices", "alerts", "users"}
        assert {column["name"] for column in inspector.get_columns("devices")} == {
            "device_id", "name", "device_type", "ip_address", "status"
        }
        assert {column["name"] for column in inspector.get_columns("alerts")} == {
            "id", "device_id", "message", "timestamp"
        }
        assert {column["name"] for column in inspector.get_columns("users")} == {
            "id", "username", "hashed_password", "role", "is_active", "created_at"
        }
    engine.dispose()


def test_api_uses_transactional_sqlite_repository(monkeypatch, tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api.db'}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr("app.main.engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    payload = {
        "name": "router",
        "device_type": "router",
        "ip_address": "192.0.2.1",
    }

    with TestClient(app) as client:
        created = client.post("/devices", json=payload)
        assert created.status_code == 201
        device_id = created.json()["device_id"]
        assert device_id == "RTR-201"
        with monkeypatch.context() as duplicate_patch:
            duplicate_patch.setattr(
                "app.services.device_service.next_device_id",
                lambda _device_ids: parse_device_id(device_id),
            )
            assert client.post("/devices", json=payload).status_code == 409
        assert client.post("/devices", json={**payload, "ip_address": "invalid"}).status_code == 422
        assert client.get(f"/devices/{uuid4()}").status_code == 404
        assert client.get("/devices").json() == [created.json()]
        assert client.get(f"/devices/{device_id}/probe").json() == {
            "device_id": device_id, "reachable": True, "simulated": True,
        }
        assert client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 200
        assert client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 200
        assert client.get("/devices/summary").json() == {
            "total_devices": 1,
            "online_count": 0,
            "offline_count": 1,
            "device_types": ["router"],
        }
        alerts = client.get("/alerts").json()
        assert len(alerts) == 1
        assert alerts[0]["device_id"] == device_id
        assert alerts[0]["message"] == f"Device {device_id} went offline."

    with TestClient(app) as client:
        assert client.get(f"/devices/{device_id}").json()["status"] == "offline"
        assert len(client.get("/alerts").json()) == 1
        second = client.post("/devices", json={**payload, "status": "offline"})
        assert second.status_code == 201
        assert second.json()["device_id"] == "RTR-202"
        assert len(client.get("/alerts").json()) == 1
    engine.dispose()


def test_api_rolls_back_status_when_alert_saving_fails(monkeypatch, tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api-rollback.db'}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr("app.main.engine", engine)
    session_factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", session_factory)

    with TestClient(app, raise_server_exceptions=False) as client:
        created = client.post("/devices", json={
            "name": "router", "device_type": "router", "ip_address": "192.0.2.1",
        })
        assert created.status_code == 201
        device_id = created.json()["device_id"]

        original_save_alert = SQLAlchemyDeviceRepository.save_alert
        staged_changes = []

        def fail_alert(repository, alert) -> None:
            original_save_alert(repository, alert)
            repository._session.flush()
            staged_device = repository._session.get(DeviceRow, parse_device_id(device_id))
            staged_alerts = repository._session.scalars(select(AlertRow)).all()
            staged_changes.append((staged_device.status, len(staged_alerts)))
            raise RuntimeError("alert storage failed")

        monkeypatch.setattr(SQLAlchemyDeviceRepository, "save_alert", fail_alert)
        assert client.patch(
            f"/devices/{device_id}/status", json={"status": "offline"}
        ).status_code == 500
        assert staged_changes == [("offline", 1)]

    with session_factory() as session:
        assert session.get(DeviceRow, parse_device_id(device_id)).status == "online"
        assert session.scalars(select(AlertRow)).all() == []
    engine.dispose()


def test_api_does_not_fall_back_when_database_is_unavailable(monkeypatch, tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'unavailable.db'}")
    monkeypatch.setattr("app.main.engine", engine)

    def unavailable_session():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(database, "SessionLocal", unavailable_session)
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/devices").status_code == 500
    engine.dispose()


def test_startup_migrates_existing_device_and_alert_ids(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    Base.metadata.create_all(bind=engine)
    legacy_id = uuid4()
    with Session(engine) as session:
        session.add(
            DeviceRow(
                device_id=legacy_id,
                name="router",
                device_type="router",
                ip_address="192.0.2.1",
                status="offline",
            )
        )
        session.add(
            AlertRow(
                device_id=legacy_id,
                message=f"Device {legacy_id} went offline.",
                timestamp=datetime.now(timezone.utc),
            )
        )
        session.commit()

    migrate_legacy_device_ids(engine)

    with Session(engine) as session:
        migrated_id = parse_device_id("RTR-201")
        assert session.get(DeviceRow, migrated_id) is not None
        alert = session.scalars(select(AlertRow)).one()
        assert alert.device_id == migrated_id
        assert alert.message == "Device RTR-201 went offline."
    engine.dispose()


def test_sqlalchemy_repository_round_trip_and_alert_rule(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'repository.db'}")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    device = DeviceResponse(
        device_id=uuid4(),
        name="edge-router",
        device_type="router",
        ip_address="192.0.2.10",
        status="online",
    )

    with session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        service = DeviceService(repository)
        assert service.register(device) == device
        assert repository.get_device(device.device_id) == device
        assert repository.list_devices() == [device]
        assert service.update_status(device.device_id, "offline").status == "offline"
        service.update_status(device.device_id, "offline")
        assert len(repository.list_alerts()) == 1
        session.commit()

    with session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.get_device(device.device_id).status == "offline"
        alert = repository.list_alerts()[0]
        assert alert.device_id == device.device_id
        assert alert.message == f"Device {device.device_id} went offline."
        assert alert.timestamp.tzinfo == timezone.utc
        assert repository.delete_device(device.device_id) is True
        assert repository.get_device(device.device_id) is None
        assert repository.delete_device(device.device_id) is False
        assert repository.update_status(device.device_id, "online") is None
        session.rollback()

    with session_factory() as session:
        assert SQLAlchemyDeviceRepository(session).get_device(device.device_id) is not None
    engine.dispose()


def test_sqlalchemy_repository_rolls_back_uncommitted_inserts(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'rollback.db'}")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    device_id = uuid4()

    with session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        repository.add_device(
            DeviceResponse(
                device_id=device_id,
                name="switch",
                device_type="switch",
                ip_address="192.0.2.11",
            )
        )
        repository.save_alert(
            AlertResponse(
                device_id=device_id,
                message="offline",
                timestamp=datetime.now(timezone.utc),
            )
        )
        assert len(repository.list_devices()) == len(repository.list_alerts()) == 1
        session.rollback()

    with session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.list_devices() == []
        assert repository.list_alerts() == []
    engine.dispose()


def test_sqlalchemy_repository_preserves_alert_timestamps(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'timestamps.db'}")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    device_id = uuid4()
    alerts = [
        AlertResponse(device_id=device_id, message="utc", timestamp=datetime.now(timezone.utc)),
        AlertResponse(
            device_id=device_id,
            message="offset",
            timestamp=datetime.now(timezone(timedelta(hours=5, minutes=30))),
        ),
        AlertResponse(device_id=device_id, message="naive", timestamp=datetime.now()),
    ]

    with session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        for alert in alerts:
            repository.save_alert(alert)
        session.commit()

    with session_factory() as session:
        stored_alerts = SQLAlchemyDeviceRepository(session).list_alerts()
        assert stored_alerts == alerts
        assert stored_alerts[1].timestamp.utcoffset() == timedelta(hours=5, minutes=30)
    engine.dispose()


def test_repository_works_with_existing_datetime_column(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'existing.db'}")
    metadata = MetaData()
    alerts = Table(
        "alerts",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("device_id", Uuid, nullable=False),
        Column("message", String, nullable=False),
        Column("timestamp", DateTime(timezone=True), nullable=False),
    )
    metadata.create_all(engine)
    device_id = uuid4()
    old_timestamp = datetime(2026, 1, 1, 12, 0)
    with engine.begin() as connection:
        connection.execute(
            alerts.insert(),
            {"device_id": device_id, "message": "old", "timestamp": old_timestamp},
        )

    new_alert = AlertResponse(
        device_id=device_id, message="new", timestamp=datetime.now(timezone.utc)
    )
    with Session(engine) as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.list_alerts()[0].timestamp == old_timestamp
        repository.save_alert(new_alert)
        session.commit()
    with Session(engine) as session:
        assert SQLAlchemyDeviceRepository(session).list_alerts()[1] == new_alert
    engine.dispose()


def test_function_scoped_session_commits_and_rolls_back(monkeypatch, tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'transactions.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", session_factory)
    test_app = FastAPI()
    device_id = uuid4()

    @test_app.post("/device")
    def create_device(session: SessionDependency) -> dict[str, str]:
        session.add(
            DeviceRow(
                device_id=device_id,
                name="router",
                device_type="router",
                ip_address="192.0.2.1",
                status="online",
            )
        )
        return {"status": "created"}

    @test_app.post("/rollback")
    def fail_request(session: SessionDependency) -> None:
        session.add(
            AlertRow(
                device_id=device_id,
                message="discarded",
                timestamp=datetime.now(timezone.utc),
            )
        )
        session.flush()
        raise HTTPException(status_code=400, detail="failure")

    with TestClient(test_app, raise_server_exceptions=False) as client:
        assert client.post("/device").status_code == 200
        assert client.post("/device").status_code == 500
        assert client.post("/rollback").status_code == 400

    with session_factory() as session:
        assert len(session.scalars(select(DeviceRow)).all()) == 1
        assert session.scalars(select(AlertRow)).all() == []

    engine.dispose()