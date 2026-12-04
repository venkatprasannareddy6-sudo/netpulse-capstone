from datetime import timezone
from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
)


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        row = DeviceRow(
            device_id=device.device_id,
            name=device.name,
            device_type=device.device_type,
            ip_address=str(device.ip_address),
            status=device.status,
        )
        self._session.add(row)
        return DeviceResponse.model_validate(row, from_attributes=True)

    def list_devices(
        self,
        status: Optional[DeviceStatus] = None,
        device_type: Optional[DeviceType] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[DeviceResponse]:
        statement = select(DeviceRow)
        if status is not None:
            statement = statement.where(DeviceRow.status == status)
        if device_type is not None:
            statement = statement.where(DeviceRow.device_type == device_type)
        if search:
            pattern = f"%{search}%"
            statement = statement.where(
                or_(
                    DeviceRow.name.ilike(pattern),
                    DeviceRow.device_id.ilike(pattern),
                )
            )
        statement = statement.order_by(DeviceRow.device_id.asc())
        if offset:
            statement = statement.offset(offset)
        if limit is not None:
            statement = statement.limit(limit)
        rows = self._session.scalars(statement).all()
        return [DeviceResponse.model_validate(row, from_attributes=True) for row in rows]

    def get_device(self, device_id: str) -> Optional[DeviceResponse]:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None
        return DeviceResponse.model_validate(row, from_attributes=True)

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> Optional[DeviceResponse]:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None
        row.status = status
        return DeviceResponse.model_validate(row, from_attributes=True)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        self._session.add(
            AlertRow(
                device_id=alert.device_id,
                message=alert.message,
                timestamp=alert.timestamp,
            )
        )
        return alert.model_copy(deep=True)

    def list_alerts(self) -> List[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [
            AlertResponse(
                device_id=row.device_id,
                message=row.message,
                timestamp=(
                    row.timestamp.replace(tzinfo=timezone.utc)
                    if row.timestamp.tzinfo is None
                    else row.timestamp
                ),
            )
            for row in rows
        ]
