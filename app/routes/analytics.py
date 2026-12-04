from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.database import SessionDependency
from app.db.models import AlertRow, DeviceRow, UserRow
from app.auth import get_current_user
from app.models import (
    DeviceAnalyticsResponse,
    DeviceTypeAnalytics,
    LatestAlert,
    RepeatedAlertDevice,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/devices", response_model=DeviceAnalyticsResponse)
def get_device_analytics(session: SessionDependency, _current_user: Annotated[UserRow, Depends(get_current_user)]) -> DeviceAnalyticsResponse:
    device_rows = session.scalars(select(DeviceRow)).all()
    total_devices = len(device_rows)
    online_count = sum(row.status == "online" for row in device_rows)
    offline_count = sum(row.status == "offline" for row in device_rows)

    by_type: list[DeviceTypeAnalytics] = []
    for device_type in ("router", "switch", "server"):
        matching = [row for row in device_rows if row.device_type == device_type]
        by_type.append(
            DeviceTypeAnalytics(
                device_type=device_type,
                total=len(matching),
                online=sum(row.status == "online" for row in matching),
                offline=sum(row.status == "offline" for row in matching),
            )
        )

    alert_count = session.scalar(select(func.count()).select_from(AlertRow)) or 0

    repeated_rows = session.execute(
        select(AlertRow.device_id, func.count(AlertRow.id).label("alert_count"))
        .group_by(AlertRow.device_id)
        .having(func.count(AlertRow.id) > 1)
        .order_by(func.count(AlertRow.id).desc(), AlertRow.device_id)
    ).all()
    repeated: list[RepeatedAlertDevice] = []
    for device_id, count in repeated_rows:
        device = session.get(DeviceRow, device_id)
        if device is not None:
            repeated.append(
                RepeatedAlertDevice(
                    device_id=device_id,
                    name=device.name,
                    alert_count=count,
                )
            )

    latest_rows = session.execute(
        select(AlertRow)
        .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        .limit(10)
    ).scalars()
    latest: list[LatestAlert] = []
    for alert in latest_rows:
        device = session.get(DeviceRow, alert.device_id)
        if device is not None:
            latest.append(
                LatestAlert(
                    device_id=alert.device_id,
                    name=device.name,
                    message=alert.message,
                    timestamp=alert.timestamp,
                )
            )

    return DeviceAnalyticsResponse(
        total_devices=total_devices,
        online_count=online_count,
        offline_count=offline_count,
        by_device_type=by_type,
        total_alerts=alert_count,
        repeated_alert_devices=repeated,
        latest_alerts=latest,
    )
