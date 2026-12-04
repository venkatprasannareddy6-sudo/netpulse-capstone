import asyncio
from ipaddress import IPv4Address

import pytest

from app.models import DeviceCreate, DeviceStatus
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


def make_device(
    device_id: str = "RTR-101", status: DeviceStatus = "online"
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Branch Router",
        device_type="router",
        ip_address=IPv4Address("192.168.10.1"),
        status=status,
    )


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


def test_register_device(service: DeviceService) -> None:
    device = service.register(make_device())
    assert device.device_id == "RTR-101"
    assert device.status == "online"


def test_duplicate_registration_raises_error(service: DeviceService) -> None:
    service.register(make_device())
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_missing_device_raises_error(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")


def test_initial_offline_registration_does_not_create_alert(
    service: DeviceService,
) -> None:
    service.register(make_device(status="offline"))
    assert service.list_alerts() == []


def test_online_to_offline_creates_one_alert(service: DeviceService) -> None:
    service.register(make_device())
    service.update_status("RTR-101", "offline")
    alerts = service.list_alerts()

    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert alerts[0].timestamp.tzinfo is not None


def test_repeated_offline_update_does_not_create_another_alert(
    service: DeviceService,
) -> None:
    service.register(make_device())
    service.update_status("RTR-101", "offline")
    service.update_status("RTR-101", "offline")

    assert len(service.list_alerts()) == 1


def test_empty_summary(service: DeviceService) -> None:
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_summary_counts_and_sorted_unique_types(service: DeviceService) -> None:
    service.register(make_device())
    service.register(
        DeviceCreate(
            device_id="SW-102",
            name="Floor Switch",
            device_type="switch",
            ip_address=IPv4Address("192.168.10.2"),
        )
    )
    service.register(make_device(device_id="RTR-103"))
    service.update_status("RTR-101", "offline")

    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_missing_device_update_raises_error(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_simulated_device_probe() -> None:
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
