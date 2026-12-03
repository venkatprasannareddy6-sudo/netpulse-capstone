import asyncio
import io
import json
import logging
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import structlog
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import logging_config
from app.db.database import Base
from app.device_ids import format_device_id
from app.models import DeviceCreate, DeviceResponse
from app.repositories.contracts import DeviceRepository
from app.repositories.device_repository import InMemoryDeviceRepository
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture(params=["memory", "sqlalchemy"])
def repository(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[DeviceRepository]:
    if request.param == "memory":
        yield InMemoryDeviceRepository()
    else:
        engine = create_engine(f"sqlite:///{tmp_path / 'service.db'}")
        Base.metadata.create_all(bind=engine)
        with Session(engine) as session:
            yield SQLAlchemyDeviceRepository(session)
        engine.dispose()


@pytest.fixture
def service(repository: DeviceRepository) -> DeviceService:
    return DeviceService(repository)


def make_device(
    status: str = "online", device_type: str = "router"
) -> DeviceResponse:
    return DeviceResponse(
        device_id=uuid4(),
        name="edge-router",
        device_type=device_type,
        ip_address="192.0.2.10",
        status=status,
    )


def test_register_stores_device(
    service: DeviceService, repository: DeviceRepository
) -> None:
    device = make_device()

    registered = service.register(device)

    assert registered == device
    assert repository.get_device(device.device_id) == device


def test_register_raises_for_duplicate_id(service: DeviceService) -> None:
    device = make_device()
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_get_and_update_status_raise_for_missing_device(service: DeviceService) -> None:
    missing_id = uuid4()

    with pytest.raises(DeviceNotFoundError):
        service.get(missing_id)
    with pytest.raises(DeviceNotFoundError):
        service.update_status(missing_id, "offline")


def test_empty_device_summary(service: DeviceService) -> None:
    summary = service.get_device_summary()

    assert summary.total_devices == 0
    assert summary.online_count == 0
    assert summary.offline_count == 0
    assert summary.device_types == []


def test_populated_device_summary_counts_and_sorts_unique_types(
    service: DeviceService,
) -> None:
    service.register(make_device(device_type="switch"))
    service.register(make_device(device_type="router"))
    service.register(make_device(status="offline", device_type="router"))

    summary = service.get_device_summary()

    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_initial_offline_registration_does_not_create_alert(
    service: DeviceService, repository: DeviceRepository
) -> None:
    device = make_device(status="offline")

    service.register(device)

    assert repository.list_alerts() == []


def test_online_to_offline_transition_creates_one_alert(
    service: DeviceService, repository: DeviceRepository
) -> None:
    device = make_device()
    service.register(device)

    service.update_status(device.device_id, "offline")

    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].message == f"Device {device.device_id} went offline."
    assert alerts[0].timestamp.tzinfo == timezone.utc


def test_repeated_offline_update_does_not_create_another_alert(
    service: DeviceService, repository: DeviceRepository
) -> None:
    device = make_device()
    service.register(device)

    service.update_status(device.device_id, "offline")
    service.update_status(device.device_id, "offline")

    assert len(repository.list_alerts()) == 1


def test_simulate_device_probe_returns_deterministic_result() -> None:
    result = asyncio.run(simulate_device_probe("sample-device"))

    assert result == {
        "device_id": "sample-device",
        "reachable": True,
        "simulated": True,
    }


def test_registration_event_is_safe_and_missing_service_lookup_is_silent(
    service: DeviceService,
) -> None:
    logging_config.configure_logging()
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    device = service.create_device(
        DeviceCreate(
            name="edge-router",
            device_type="router",
            ip_address="192.0.2.10",
        )
    )

    missing_id = uuid4()
    try:
        with pytest.raises(DeviceNotFoundError):
            service.get(missing_id)
    finally:
        handler.setStream(previous_stream)

    events = [json.loads(line) for line in captured_output.getvalue().splitlines()]
    assert len(events) == 1
    assert [
        {key: value for key, value in event.items() if key != "timestamp"}
        for event in events
    ] == [
        {
            "event": "device_registered",
            "level": "info",
            "device_id": format_device_id(device.device_id),
        },
    ]
    for event in events:
        assert set(event) == {"event", "level", "timestamp", "device_id"}
        datetime.fromisoformat(event["timestamp"])


def test_logging_configuration_runs_once_without_replacing_handlers() -> None:
    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    uvicorn_logger = logging.getLogger("uvicorn.error")
    uvicorn_handlers = list(uvicorn_logger.handlers)

    logging_config.configure_logging()
    configured_handlers = list(logging.getLogger("app").handlers)
    logging_config.configure_logging()

    assert logging.getLogger().handlers == original_handlers
    assert uvicorn_logger.handlers == uvicorn_handlers
    assert logging.getLogger("app").handlers == configured_handlers
    assert sum(
        getattr(handler, "_netpulse_json_handler", False)
        for handler in configured_handlers
    ) == 1
    assert logging.getLogger("app").level == logging.INFO
    assert logging.getLogger("app").propagate is False


def test_sensitive_log_fields_are_redacted_without_masking_safe_fields() -> None:
    logging_config.configure_logging()
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    try:
        structlog.get_logger("app.redaction_demo").info(
            "redaction_demo",
            token="DEMO-DO-NOT-USE",
            device_id="RTRTEST",
            Password="FAKE-PASSWORD",
            API_KEY="FAKE-API-KEY",
            Authorization="FAKE-AUTHORIZATION",
            SECRET="FAKE-SECRET",
            nested={"token": "FAKE-NESTED-TOKEN"},
        )
    finally:
        handler.setStream(previous_stream)

    output = captured_output.getvalue()
    event = json.loads(output)
    assert event["token"] == "***"
    assert event["Password"] == "***"
    assert event["API_KEY"] == "***"
    assert event["Authorization"] == "***"
    assert event["SECRET"] == "***"
    assert event["device_id"] == "RTRTEST"
    assert event["nested"] == {"token": "FAKE-NESTED-TOKEN"}
    for fake_value in (
        "DEMO-DO-NOT-USE",
        "FAKE-PASSWORD",
        "FAKE-API-KEY",
        "FAKE-AUTHORIZATION",
        "FAKE-SECRET",
    ):
        assert fake_value not in output