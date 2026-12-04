import json
import logging
import re
from collections.abc import Iterator
from io import StringIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, get_session
from app.logging_config import configure_logging, redact_sensitive_fields
from app.main import api, app
from app.request_id import RequestTracingMiddleware
from app.auth import get_current_user
from app.db.models import UserRow


@pytest.fixture
def json_log_output() -> Iterator[StringIO]:
    configure_logging()
    app_logger = logging.getLogger("netpulse")
    handler = next(
        item for item in app_logger.handlers if getattr(item, "_netpulse_json_handler", False)
    )
    original_stream = handler.stream
    output = StringIO()
    handler.setStream(output)
    try:
        yield output
    finally:
        handler.setStream(original_stream)


@pytest.fixture
def test_client(tmp_path: Path) -> Iterator[TestClient]:
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'request-tracing.db'}",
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
        with TestClient(app) as client:
            yield client
    finally:
        api.dependency_overrides.clear()
        del api.state.database_engine
        test_engine.dispose()


def _json_events(output: str) -> list[dict]:
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


def _device(device_id: str) -> dict:
    return {
        "device_id": device_id,
        "name": "Test Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }


def test_request_id_is_generated_when_missing(test_client: TestClient) -> None:
    response = test_client.get("/health")

    assert response.status_code == 200
    assert re.fullmatch(r"[a-f0-9]{32}", response.headers["x-request-id"])


@pytest.mark.parametrize("request_id", ["invalid id", "x" * 65, "bad/slash"])
def test_invalid_request_id_is_replaced(
    test_client: TestClient, request_id: str
) -> None:
    response = test_client.get("/health", headers={"X-Request-ID": request_id})

    assert response.status_code == 200
    assert response.headers["x-request-id"] != request_id
    assert re.fullmatch(r"[a-f0-9]{32}", response.headers["x-request-id"])


def test_workflow_events_share_request_id_and_alert_is_not_duplicated(
    test_client: TestClient, json_log_output: StringIO
) -> None:
    request_id = "lab-trace-test-201"
    headers = {"X-Request-ID": request_id}
    device_id = "RTR-TEST-201"

    created = test_client.post("/devices", json=_device(device_id), headers=headers)
    assert created.status_code == 201
    changed = test_client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}, headers=headers
    )
    repeated = test_client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}, headers=headers
    )
    alerts = test_client.get("/alerts")

    assert changed.status_code == repeated.status_code == 200
    assert changed.headers["x-request-id"] == request_id
    assert repeated.headers["x-request-id"] == request_id
    assert len([alert for alert in alerts.json() if alert["device_id"] == device_id]) == 1

    events = _json_events(json_log_output.getvalue())
    correlated_events = [
        event for event in events if event.get("request_id") == request_id
    ]
    workflow_events = {
        event["event"]: event
        for event in correlated_events
    }
    assert {
        "device_registration_requested",
        "device_registered",
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    }.issubset(workflow_events)
    for event_name in (
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    ):
        assert workflow_events[event_name]["request_id"] == request_id
    assert workflow_events["device_registered"]["device_id"] == device_id
    assert workflow_events["device_status_changed"]["level"] == "info"
    assert "timestamp" in workflow_events["device_status_changed"]
    assert workflow_events["request_completed"]["status_code"] == 200
    assert workflow_events["request_completed"]["path"] == "/devices/{device_id}/status"
    assert sum(
        event["event"] == "device_status_changed" for event in correlated_events
    ) == 1
    assert sum(
        event["event"] == "offline_alert_created" for event in correlated_events
    ) == 1


def test_not_found_logs_one_warning_and_completion(
    test_client: TestClient, json_log_output: StringIO
) -> None:
    response = test_client.get(
        "/devices/UNKNOWN-404", headers={"X-Request-ID": "lab-trace-301"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Device UNKNOWN-404 not found."}
    assert response.headers["x-request-id"] == "lab-trace-301"
    events = [
        event
        for event in _json_events(json_log_output.getvalue())
        if event.get("request_id") == "lab-trace-301"
    ]
    warnings = [event for event in events if event.get("level") == "warning"]
    completion = next(event for event in events if event["event"] == "request_completed")

    assert len(warnings) == 1
    assert warnings[0]["event"] == "device_not_found"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["device_id"] == "UNKNOWN-404"
    assert completion["status_code"] == 404


def test_sensitive_fields_are_redacted_without_hiding_safe_fields() -> None:
    event = redact_sensitive_fields(
        None,
        "info",
        {
            "token": "DEMO-DO-NOT-USE",
            "API_KEY": "DEMO-KEY",
            "device_id": "RTR-TEST",
        },
    )

    rendered = json.dumps(event)
    assert "DEMO-DO-NOT-USE" not in rendered
    assert "DEMO-KEY" not in rendered
    assert event["token"] == event["API_KEY"] == "***"
    assert event["device_id"] == "RTR-TEST"


def test_unexpected_error_is_redacted_traced_and_returns_request_id(
    json_log_output: StringIO,
) -> None:
    broken_api = FastAPI()

    @broken_api.get("/explode")
    def explode() -> None:
        raise RuntimeError("DEMO-SECRET-MUST-NOT-BE-LOGGED")

    client = TestClient(
        RequestTracingMiddleware(broken_api), raise_server_exceptions=False
    )
    response = client.get("/explode", headers={"X-Request-ID": "lab-trace-500"})

    assert response.status_code == 500
    assert response.headers["x-request-id"] == "lab-trace-500"
    output = json_log_output.getvalue()
    assert "DEMO-SECRET-MUST-NOT-BE-LOGGED" not in output
    events = [
        event
        for event in _json_events(output)
        if event.get("request_id") == "lab-trace-500"
    ]
    failed = next(event for event in events if event["event"] == "request_failed")
    completion = next(event for event in events if event["event"] == "request_completed")
    assert failed["error_type"] == "RuntimeError"
    assert failed["exception_type"] == "RuntimeError"
    assert "explode" in failed["stack_trace"]
    assert completion["status_code"] == 500