from typing import List, Optional, Protocol

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
)


class DeviceRepository(Protocol):
    def add_device(self, device: DeviceCreate) -> DeviceResponse: ...

    def list_devices(
        self,
        status: Optional[DeviceStatus] = None,
        device_type: Optional[DeviceType] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[DeviceResponse]: ...

    def get_device(self, device_id: str) -> Optional[DeviceResponse]: ...

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> Optional[DeviceResponse]: ...

    def save_alert(self, alert: AlertResponse) -> AlertResponse: ...

    def list_alerts(self) -> List[AlertResponse]: ...
