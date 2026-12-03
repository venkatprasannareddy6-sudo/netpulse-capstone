from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import AlertResponse
from app.services.device_service import DeviceService, get_device_service

router = APIRouter(tags=["alerts"])
ServiceDependency = Annotated[DeviceService, Depends(get_device_service)]


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: ServiceDependency) -> list[AlertResponse]:
    return service.list_alerts()