from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db.database import get_session
from app.models import DeviceType
from app.repositories.analytics_repository import get_device_analytics


class TypeCounts(BaseModel):
    device_type: DeviceType
    online: int
    offline: int


class DeviceAlertCount(BaseModel):
    device_id: str
    name: str
    alert_count: int


class LatestAlert(BaseModel):
    id: int
    device_id: str
    name: str
    message: str
    timestamp: datetime


class DeviceAnalytics(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    by_type: list[TypeCounts]
    total_alerts: int
    alerts_per_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestAlert]


router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/analytics/devices", response_model=DeviceAnalytics)
def device_analytics(
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> dict:
    return get_device_analytics(session)
