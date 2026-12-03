import asyncio
import io
import json
import logging
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from uuid import UUID

import pytest
import structlog
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from starlette.responses import Response

from app.db.database import get_session
from app.db.models import AlertRow, DeviceRow
from app.device_ids import parse_device_id
from app.logging_config import configure_logging
from app.main import app, request_id_middleware
from app.models import AlertResponse, DeviceResponse
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from scripts.seed_devices import DEMO_DEVICES, seed_demo_devices


@pytest.fixture
def client(database_engine: Engine) -> Iterator[TestClient]:
    test_session_factory = sessionmaker(bind=database_engine)

    def override_get_session() -> Iterator[Session]:
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_device_lifecycle(client: TestClient) -> None:
    created = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.1"},
    )

    assert created.status_code == 201
    device = created.json()
    assert set(device) == {"device_id", "name", "device_type", "ip_address", "status"}
    assert device["name"] == "router"
    assert device["status"] == "online"
    assert client.get("/devices").json() == [device]
    assert client.get(f"/devices/{device['device_id']}").json() == device
    updated = client.patch(
        f"/devices/{device['device_id']}/status", json={"status": "offline"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "offline"
    first_alerts = client.get("/alerts").json()
    assert len(first_alerts) == 1
    assert first_alerts[0]["device_id"] == device["device_id"]
    assert "went offline" in first_alerts[0]["message"]

    repeated_update = client.patch(
        f"/devices/{device['device_id']}/status", json={"status": "offline"}
    )
    assert repeated_update.status_code == 200
    assert len(client.get("/alerts").json()) == 1


def test_device_list_filters_search_and_paginates(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    payloads = [
        {"name": "edge-router", "device_type": "router", "ip_address": "192.0.2.41"},
        {"name": "edge-switch", "device_type": "switch", "ip_address": "192.0.2.42", "status": "offline"},
        {"name": "core-router", "device_type": "router", "ip_address": "192.0.2.43", "status": "offline"},
        {"name": "app-server", "device_type": "server", "ip_address": "192.0.2.44"},
    ]
    created = [client.post("/devices", json=payload).json() for payload in payloads]
    expected_ids = [device["device_id"] for device in created]

    all_devices = client.get(
        "/devices", headers={"X-Request-ID": "device-list-all-01"}
    )
    assert all_devices.status_code == 200
    assert [device["device_id"] for device in all_devices.json()] == expected_ids
    assert all_devices.headers["X-Request-ID"] == "device-list-all-01"

    filtered = client.get(
        "/devices?status=offline&device_type=router&search=CORE"
    )
    assert [device["device_id"] for device in filtered.json()] == [expected_ids[2]]
    assert [
        device["device_id"]
        for device in client.get("/devices?search=192.0.2.42").json()
    ] == [expected_ids[1]]

    page = client.get("/devices?limit=2&offset=1")
    assert [device["device_id"] for device in page.json()] == expected_ids[1:3]

    monkeypatch.setattr("app.services.device_service.DEFAULT_PAGE_SIZE", 2)
    offset_only = client.get("/devices?offset=1")
    assert [device["device_id"] for device in offset_only.json()] == expected_ids[1:3]


def test_device_list_sorts_ids_before_pagination(
    client: TestClient, database_engine: Engine
) -> None:
    device_ids = [
        UUID("00000000-0000-0000-0000-000000000003"),
        UUID("00000000-0000-0000-0000-000000000001"),
        UUID("00000000-0000-0000-0000-000000000002"),
    ]
    with Session(database_engine) as session:
        session.add_all(
            DeviceRow(
                device_id=device_id,
                name=f"device-{index}",
                device_type="router",
                ip_address=f"192.0.2.{50 + index}",
                status="online",
            )
            for index, device_id in enumerate(device_ids)
        )
        session.commit()

    response = client.get("/devices?limit=1&offset=1")
    assert response.status_code == 200
    assert [device["device_id"] for device in response.json()] == [
        str(sorted(device_ids)[1])
    ]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_device_list_rejects_invalid_pagination_and_echoes_request_id(
    client: TestClient, query: str
) -> None:
    request_id = "pagination-422"
    response = client.get(
        f"/devices?{query}", headers={"X-Request-ID": request_id}
    )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == request_id


def test_seed_demo_devices_is_idempotent_and_preserves_existing_device(
    client: TestClient, database_engine: Engine
) -> None:
    unrelated = client.post(
        "/devices",
        json={
            "name": "unrelated-device",
            "device_type": "router",
            "ip_address": "192.0.2.90",
            "status": "offline",
        },
    ).json()

    with Session(database_engine) as session:
        first_counts = seed_demo_devices(session)
        session.commit()
    with Session(database_engine) as session:
        second_counts = seed_demo_devices(session)
        session.commit()

    assert first_counts == (len(DEMO_DEVICES), 0)
    assert second_counts == (0, len(DEMO_DEVICES))
    devices = client.get("/devices").json()
    assert len(devices) == len(DEMO_DEVICES) + 1
    assert next(
        device for device in devices if device["device_id"] == unrelated["device_id"]
    ) == unrelated

    seeded = {device["name"]: device for device in devices}
    for expected in DEMO_DEVICES:
        actual = seeded[expected.name]
        assert actual["device_type"] == expected.device_type
        assert actual["ip_address"] == str(expected.ip_address)
        assert actual["status"] == expected.status


def test_offline_transition_persists_exactly_one_alert(
    client: TestClient, database_engine: Engine
) -> None:
    created = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.40"},
    )
    device_id = created.json()["device_id"]

    assert client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    ).status_code == 200
    assert client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    ).status_code == 200

    with Session(database_engine) as session:
        alerts = session.scalars(select(AlertRow)).all()

    assert len(alerts) == 1
    assert alerts[0].device_id == parse_device_id(device_id)
    assert alerts[0].message == f"Device {device_id} went offline."


def test_device_summary_returns_counts_and_sorted_unique_types(client: TestClient) -> None:
    empty_summary = client.get("/devices/summary")
    assert empty_summary.status_code == 200
    assert empty_summary.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }

    client.post(
        "/devices",
        json={"name": "switch-1", "device_type": "switch", "ip_address": "192.0.2.11"},
    )
    client.post(
        "/devices",
        json={"name": "router-1", "device_type": "router", "ip_address": "192.0.2.12"},
    )
    client.post(
        "/devices",
        json={
            "name": "router-2",
            "device_type": "router",
            "ip_address": "192.0.2.13",
            "status": "offline",
        },
    )

    summary = client.get("/devices/summary")

    assert summary.status_code == 200
    assert summary.json() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_probe_is_simulated_and_does_not_change_device_state(client: TestClient) -> None:
    created = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.20"},
    )
    device_id = created.json()["device_id"]

    probe = client.get(f"/devices/{device_id}/probe")

    assert probe.status_code == 200
    assert probe.json() == {
        "device_id": device_id,
        "reachable": True,
        "simulated": True,
    }
    assert client.get(f"/devices/{device_id}").json()["status"] == "online"
    assert client.get("/alerts").json() == []


def test_probe_returns_not_found_for_missing_device(client: TestClient) -> None:
    response = client.get("/devices/87654321-4321-8765-4321-876543218765/probe")

    assert response.status_code == 404
    assert response.json() == {"detail": "Device not found"}


def test_device_id_validation_keeps_422_for_invalid_ids(client: TestClient) -> None:
    assert client.get("/devices/not-a-device").status_code == 422
    assert client.get("/devices/RTR-999").status_code == 404


def test_health_endpoint(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_request_id_is_validated_echoed_and_bound_to_logs(
    client: TestClient,
) -> None:
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    try:
        valid = client.get(
            "/devices/RTR-999", headers={"X-Request-ID": "lab-trace_201"}
        )
        invalid = client.get(
            "/devices/RTR-999", headers={"X-Request-ID": "invalid value"}
        )
        missing = client.get("/health?access_token=query-secret")
    finally:
        handler.setStream(previous_stream)

    assert valid.status_code == invalid.status_code == 404
    assert valid.headers["X-Request-ID"] == "lab-trace_201"
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invalid.headers["X-Request-ID"])
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", missing.headers["X-Request-ID"])

    events = [json.loads(line) for line in captured_output.getvalue().splitlines()]
    warnings = [event for event in events if event["level"] == "warning"]
    completed = [event for event in events if event["event"] == "request_completed"]
    assert [event["request_id"] for event in warnings] == [
        "lab-trace_201", invalid.headers["X-Request-ID"]
    ]
    assert [event["event"] for event in completed] == [
        "request_completed",
        "request_completed",
        "request_completed",
    ]
    assert len(completed) == 3
    assert completed[-1]["path"] == "/health"
    assert [event["request_id"] for event in completed] == [
        "lab-trace_201",
        invalid.headers["X-Request-ID"],
        missing.headers["X-Request-ID"],
    ]
    for event in events:
        assert event["level"] in {"info", "warning"}
        datetime.fromisoformat(event["timestamp"])
    assert "query-secret" not in captured_output.getvalue()


def test_request_id_middleware_clears_context_before_and_after_request() -> None:
    async def exercise_middleware() -> None:
        structlog.contextvars.bind_contextvars(stale="previous-request")
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/context-check",
                "query_string": b"token=not-logged",
                "headers": [(b"x-request-id", b"trace_202")],
                "scheme": "http",
                "server": ("test", 80),
                "client": ("test", 123),
                "root_path": "",
            }
        )

        async def call_next(_request: Request) -> Response:
            assert structlog.contextvars.get_contextvars() == {
                "request_id": "trace_202"
            }
            return Response(status_code=204)

        response = await request_id_middleware(request, call_next)

        assert response.headers["X-Request-ID"] == "trace_202"
        assert structlog.contextvars.get_contextvars() == {}

    asyncio.run(exercise_middleware())


def test_device_workflow_events_are_emitted_once_with_request_context(
    client: TestClient,
) -> None:
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    payload = {
        "name": "router",
        "device_type": "router",
        "ip_address": "192.0.2.30",
    }
    try:
        created = client.post(
            "/devices", json=payload, headers={"X-Request-ID": "register-201"}
        )
        device_id = created.json()["device_id"]
        changed = client.patch(
            f"/devices/{device_id}/status",
            json={"status": "offline"},
            headers={"X-Request-ID": "status-201"},
        )
        repeated = client.patch(
            f"/devices/{device_id}/status",
            json={"status": "offline"},
            headers={"X-Request-ID": "repeat-201"},
        )
    finally:
        handler.setStream(previous_stream)

    assert created.status_code == 201
    assert changed.status_code == repeated.status_code == 200
    events = [json.loads(line) for line in captured_output.getvalue().splitlines()]
    assert [event["event"] for event in events] == [
        "device_registration_requested",
        "device_registered",
        "request_completed",
        "offline_alert_created",
        "device_status_changed",
        "request_completed",
        "request_completed",
    ]
    assert [event["request_id"] for event in events] == [
        "register-201",
        "register-201",
        "register-201",
        "status-201",
        "status-201",
        "status-201",
        "repeat-201",
    ]
    assert events[1]["device_id"] == device_id
    assert events[3]["device_id"] == device_id
    assert events[4]["device_id"] == device_id
    assert events[4]["previous_status"] == "online"
    assert events[4]["new_status"] == "offline"
    assert [event["path"] for event in events if event["event"] == "request_completed"] == [
        "/devices",
        "/devices/{device_id}/status",
        "/devices/{device_id}/status",
    ]
    assert [event["status_code"] for event in events if event["event"] == "request_completed"] == [
        201,
        200,
        200,
    ]


def test_domain_exception_handlers_emit_one_safe_warning_each(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    payload = {
        "name": "router",
        "device_type": "router",
        "ip_address": "192.0.2.31",
    }
    try:
        missing = client.get(
            "/devices/RTR-999", headers={"X-Request-ID": "missing-404"}
        )
        created = client.post("/devices", json=payload)
        device_id = created.json()["device_id"]
        with monkeypatch.context() as duplicate_patch:
            duplicate_patch.setattr(
                "app.services.device_service.next_device_id",
                lambda _device_ids: parse_device_id(device_id),
            )
            duplicate = client.post(
                "/devices", json=payload, headers={"X-Request-ID": "duplicate-409"}
            )
    finally:
        handler.setStream(previous_stream)

    assert missing.status_code == 404
    assert duplicate.status_code == 409
    events = [json.loads(line) for line in captured_output.getvalue().splitlines()]
    warnings = [event for event in events if event["level"] == "warning"]
    assert len(warnings) == 2
    assert [(event["error_type"], event["device_id"]) for event in warnings] == [
        ("DeviceNotFoundError", "RTR-999"),
        ("DeviceAlreadyExistsError", device_id),
    ]
    assert all(event["event"] == "domain_error" for event in warnings)
    assert not any(event["event"] == "device_not_found" for event in events)
    assert len([event for event in events if event["event"] == "request_completed"]) == 3


def test_unexpected_exception_logs_safe_stack_and_one_completion() -> None:
    configure_logging()
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    captured_output = io.StringIO()
    previous_stream = handler.setStream(captured_output)
    secret_exception = "postgresql://admin:secret@db.invalid/app"

    async def exercise_failure() -> None:
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/failure",
                "query_string": b"token=query-secret",
                "headers": [(b"x-request-id", b"failure-500")],
                "scheme": "http",
                "server": ("test", 80),
                "client": ("test", 123),
                "root_path": "",
            }
        )

        async def fail(_request: Request) -> Response:
            raise RuntimeError(secret_exception)

        with pytest.raises(RuntimeError, match="postgresql"):
            await request_id_middleware(request, fail)

    try:
        asyncio.run(exercise_failure())
    finally:
        handler.setStream(previous_stream)

    output = captured_output.getvalue()
    events = [json.loads(line) for line in output.splitlines()]
    assert [event["event"] for event in events] == [
        "request_failed",
        "request_completed",
    ]
    failure = events[0]
    assert failure["error_type"] == "RuntimeError"
    assert failure["stack_trace"]
    assert failure["request_id"] == "failure-500"
    assert secret_exception not in output
    assert "query-secret" not in output
    assert events[1]["path"] == "/failure"
    assert events[1]["status_code"] == 500


def test_openapi_documents_examples_errors_and_success_codes() -> None:
    schema = app.openapi()
    paths = schema["paths"]
    create_device = paths["/devices"]["post"]
    get_device = paths["/devices/{device_id}"]["get"]
    update_status = paths["/devices/{device_id}/status"]["patch"]
    model_schemas = schema["components"]["schemas"]

    assert create_device["responses"]["201"]
    assert create_device["responses"]["409"]["content"]["application/json"]
    assert get_device["responses"]["404"]["content"]["application/json"]
    assert update_status["responses"]["404"]["content"]["application/json"]
    assert update_status["responses"]["200"]
    assert model_schemas["DeviceCreate"]["examples"][0]["ip_address"] == "192.0.2.10"
    assert model_schemas["StatusUpdate"]["examples"][0]["status"] == "offline"


def test_device_rejects_non_ipv4_address(client: TestClient) -> None:
    response = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "2001:db8::1"},
    )

    assert response.status_code == 422


def test_domain_errors_use_application_exception_handlers(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing_id = "87654321-4321-8765-4321-876543218765"
    not_found = client.get(f"/devices/{missing_id}")
    assert not_found.status_code == 404
    assert not_found.json() == {"detail": "Device not found"}

    duplicate_id = UUID("12345678-1234-5678-1234-567812345678")
    payload = {
        "name": "router",
        "device_type": "router",
        "ip_address": "192.0.2.10",
    }
    with monkeypatch.context() as duplicate_patch:
        duplicate_patch.setattr(
            "app.services.device_service.next_device_id",
            lambda _device_ids: duplicate_id,
        )
        assert client.post("/devices", json=payload).status_code == 201
        conflict = client.post("/devices", json=payload)
    assert conflict.status_code == 409
    assert conflict.json() == {"detail": "Device already exists"}


def test_in_memory_repository_isolates_instances_and_returns_copies() -> None:
    repository = InMemoryDeviceRepository()
    other_repository = InMemoryDeviceRepository()
    device = DeviceResponse(
        device_id="12345678-1234-5678-1234-567812345678",
        name="router",
        device_type="router",
        ip_address="192.0.2.1",
    )

    repository.add_device(device)
    device.name = "changed input"
    retrieved = repository.get_device(device.device_id)
    assert retrieved is not None
    retrieved.name = "changed result"
    assert repository.list_devices()[0].name == "router"
    assert other_repository.list_devices() == []

    updated = repository.update_status(device.device_id, "offline")
    assert updated is not None
    updated.status = "online"
    assert repository.get_device(device.device_id).status == "offline"

    alert = AlertResponse(
        device_id=device.device_id,
        message="Device disconnected",
        timestamp="2026-11-30T12:00:00Z",
    )
    repository.save_alert(alert)
    alert.message = "changed input"
    listed_alerts = repository.list_alerts()
    listed_alerts[0].message = "changed result"
    assert repository.list_alerts()[0].message == "Device disconnected"
    assert other_repository.list_alerts() == []


def test_service_rejects_duplicate_and_missing_devices() -> None:
    service = DeviceService(InMemoryDeviceRepository())
    device = DeviceResponse(
        device_id="12345678-1234-5678-1234-567812345678",
        name="router",
        device_type="router",
        ip_address="192.0.2.1",
    )

    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)
    with pytest.raises(DeviceNotFoundError):
        service.get(UUID("87654321-4321-8765-4321-876543218765"))
    with pytest.raises(DeviceNotFoundError):
        service.update_status(UUID("87654321-4321-8765-4321-876543218765"), "offline")


def test_offline_alert_only_on_online_to_offline_transition() -> None:
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    initial_offline = DeviceResponse(
        device_id="12345678-1234-5678-1234-567812345678",
        name="server",
        device_type="server",
        ip_address="192.0.2.2",
        status="offline",
    )
    online = DeviceResponse(
        device_id="87654321-4321-8765-4321-876543218765",
        name="switch",
        device_type="switch",
        ip_address="192.0.2.3",
    )

    service.register(initial_offline)
    service.update_status(initial_offline.device_id, "offline")
    assert repository.list_alerts() == []

    service.register(online)
    service.update_status(online.device_id, "offline")
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == online.device_id
    assert alerts[0].message == f"Device {online.device_id} went offline."
    assert alerts[0].timestamp.tzinfo == timezone.utc

    service.update_status(online.device_id, "offline")
    assert len(repository.list_alerts()) == 1