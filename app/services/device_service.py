from typing import List

import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_fields
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger("netpulse")


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered_device = self._repository.add_device(device)
        logger.info(
            "device_registered",
            **safe_device_fields(device.device_id),
        )
        return registered_device

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> List[DeviceResponse]:
        return self._repository.list_devices(
            status=status,
            device_type=device_type,
            search=search,
            limit=limit,
            offset=offset,
        )

    def get_device_summary(self) -> DeviceSummary:
        devices = self._repository.list_devices()
        return DeviceSummary(
            total_devices=len(devices),
            online_count=sum(device.status == "online" for device in devices),
            offline_count=sum(device.status == "offline" for device in devices),
            device_types=sorted({device.device_type for device in devices}),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)

        updated_device = self._repository.update_status(device_id, status)
        if updated_device is None:
            raise DeviceNotFoundError(device_id)

        if device.status != status:
            if device.status == "online" and status == "offline":
                create_offline_alert(self._repository, device_id)

            logger.info(
                "device_status_changed",
                **safe_device_fields(device_id),
                status=status,
            )
        return updated_device

    def list_alerts(self) -> List[AlertResponse]:
        return self._repository.list_alerts()
