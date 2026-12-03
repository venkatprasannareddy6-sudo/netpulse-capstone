from uuid import UUID

from app.device_ids import format_device_id
from app.models import (
    AlertResponse,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
    StatusUpdate,
)


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self._devices: dict[UUID, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, device: DeviceResponse) -> None:
        self._devices[device.device_id] = device.model_copy(deep=True)

    def list_devices(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = sorted(self._devices.values(), key=lambda device: device.device_id)
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device for device in devices if device.device_type == device_type
            ]
        if search and search.strip():
            query = search.strip().casefold()
            devices = [
                device
                for device in devices
                if query
                in " ".join(
                    (
                        format_device_id(device.device_id),
                        device.name,
                        device.device_type,
                        str(device.ip_address),
                    )
                ).casefold()
            ]
        start = offset or 0
        if limit is not None:
            devices = devices[start : start + limit]
        elif offset is not None:
            devices = devices[start:]
        return [device.model_copy(deep=True) for device in devices]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        if device is None:
            return None
        device.status = StatusUpdate(status=status).status
        return device.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> None:
        self._alerts.append(alert.model_copy(deep=True))

    def list_alerts(self) -> list[AlertResponse]:
        return [alert.model_copy(deep=True) for alert in self._alerts]

    def delete_device(self, device_id: UUID) -> bool:
        return self._devices.pop(device_id, None) is not None