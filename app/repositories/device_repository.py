from typing import Dict, List, Optional

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
)


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self._devices: Dict[str, DeviceResponse] = {}
        self._alerts: List[AlertResponse] = []

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        stored_device = DeviceResponse(**device.model_dump())
        self._devices[stored_device.device_id] = stored_device
        return stored_device.model_copy(deep=True)

    def list_devices(
        self,
        status: Optional[DeviceStatus] = None,
        device_type: Optional[DeviceType] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[DeviceResponse]:
        devices = sorted(self._devices.values(), key=lambda device: device.device_id)
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device for device in devices if device.device_type == device_type
            ]
        if search:
            search_term = search.casefold()
            devices = [
                device
                for device in devices
                if search_term in device.name.casefold()
                or search_term in device.device_id.casefold()
            ]

        devices = devices[offset:]
        if limit is not None:
            devices = devices[:limit]
        return [device.model_copy(deep=True) for device in devices]

    def get_device(self, device_id: str) -> Optional[DeviceResponse]:
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device is not None else None

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> Optional[DeviceResponse]:
        device = self._devices.get(device_id)
        if device is None:
            return None

        device.status = status
        return device.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        self._alerts.append(alert.model_copy(deep=True))
        return alert.model_copy(deep=True)

    def list_alerts(self) -> List[AlertResponse]:
        return [alert.model_copy(deep=True) for alert in self._alerts]
