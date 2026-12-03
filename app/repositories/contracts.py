from typing import Protocol
from uuid import UUID

from app.models import AlertResponse, DeviceResponse, DeviceStatus, DeviceType


class DeviceRepository(Protocol):
    def add_device(self, device: DeviceResponse) -> None: ...

    def list_devices(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]: ...

    def get_device(self, device_id: UUID) -> DeviceResponse | None: ...

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None: ...

    def save_alert(self, alert: AlertResponse) -> None: ...

    def list_alerts(self) -> list[AlertResponse]: ...

    def delete_device(self, device_id: UUID) -> bool: ...