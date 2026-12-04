from typing import Annotated, List

from fastapi import APIRouter, Depends, Query, status
from starlette.concurrency import run_in_threadpool
import structlog

from app.dependencies import get_device_service
from app.auth import get_current_user, require_admin
from app.logging_config import safe_device_fields
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    ProbeResponse,
    StatusUpdate,
    DeviceStatus,
    DeviceType,
)
from app.services.device_service import DeviceService
from app.services.probe import ProbeResult, simulate_device_probe


ServiceDependency = Annotated[
    DeviceService, Depends(get_device_service, scope="function")
]
logger = structlog.get_logger("netpulse")
DEFAULT_PAGE_SIZE = 20


def create_devices_router() -> APIRouter:
    router = APIRouter(dependencies=[Depends(get_current_user)])

    @router.post(
        "/devices",
        response_model=DeviceResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin)],
        responses={
            status.HTTP_409_CONFLICT: {
                "description": "A device with this device_id already exists."
            }
        },
    )
    def register_device(device: DeviceCreate, service: ServiceDependency) -> DeviceResponse:
        logger.info(
            "device_registration_requested",
            **safe_device_fields(device.device_id),
        )
        return service.register(device)

    @router.get("/devices", response_model=List[DeviceResponse])
    def list_devices(
        service: ServiceDependency,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: Annotated[int | None, Query(ge=1, le=100)] = None,
        offset: Annotated[int | None, Query(ge=0)] = None,
    ) -> List[DeviceResponse]:
        effective_limit = (
            DEFAULT_PAGE_SIZE if offset is not None and limit is None else limit
        )
        return service.list(
            status=status,
            device_type=device_type,
            search=search,
            limit=effective_limit,
            offset=offset or 0,
        )

    @router.get("/devices/summary", response_model=DeviceSummary)
    def get_device_summary(service: ServiceDependency) -> DeviceSummary:
        return service.get_device_summary()

    @router.get(
        "/devices/{device_id}",
        response_model=DeviceResponse,
        responses={
            status.HTTP_404_NOT_FOUND: {"description": "Device not found."}
        },
    )
    def get_device(device_id: str, service: ServiceDependency) -> DeviceResponse:
        return service.get(device_id)

    @router.get(
        "/devices/{device_id}/probe",
        response_model=ProbeResponse,
        responses={
            status.HTTP_404_NOT_FOUND: {"description": "Device not found."}
        },
    )
    async def probe_device(device_id: str, service: ServiceDependency) -> ProbeResult:
        await run_in_threadpool(service.get, device_id)
        return await simulate_device_probe(device_id)

    @router.patch(
        "/devices/{device_id}/status",
        response_model=DeviceResponse,
        dependencies=[Depends(require_admin)],
        responses={
            status.HTTP_404_NOT_FOUND: {"description": "Device not found."}
        },
    )
    def update_device_status(
        device_id: str, update: StatusUpdate, service: ServiceDependency
    ) -> DeviceResponse:
        return service.update_status(device_id, update.status)

    @router.get("/alerts", response_model=List[AlertResponse])
    def list_alerts(service: ServiceDependency) -> List[AlertResponse]:
        return service.list_alerts()

    return router
