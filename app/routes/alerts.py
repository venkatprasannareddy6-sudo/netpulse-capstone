from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import AlertResponse
from app.services.device_service import DeviceService, get_device_service
from app.auth import get_current_user
from app.db.models import UserRow

router = APIRouter(tags=["alerts"])
ServiceDependency = Annotated[DeviceService, Depends(get_device_service)]


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: ServiceDependency, _current_user: Annotated[UserRow, Depends(get_current_user)]) -> list[AlertResponse]:
    return service.list_alerts()