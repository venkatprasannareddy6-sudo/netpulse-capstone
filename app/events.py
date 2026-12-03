from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import UUID

import structlog

from app.device_ids import format_device_id
from app.models import AlertResponse

if TYPE_CHECKING:
    from app.repositories.contracts import DeviceRepository

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class DeviceCreated:
    device_id: UUID
    name: str


@dataclass(frozen=True)
class DeviceDeleted:
    device_id: UUID


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[Any], list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type[Any], handler: Callable[[Any], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: Any) -> None:
        for handler in self._handlers[type(event)]:
            handler(event)


def create_offline_alert(repository: DeviceRepository, device_id: UUID) -> None:
    alert = AlertResponse(
        device_id=device_id,
        message=f"Device {format_device_id(device_id)} went offline.",
        timestamp=datetime.now(timezone.utc),
    )
    repository.save_alert(alert)
    logger.info("offline_alert_created", device_id=format_device_id(device_id))