from typing import Annotated
from fastapi import APIRouter, Depends, Path, Query, status
import structlog

from app.device_ids import (
    DEVICE_ID_PATH_PATTERN,
    format_device_id,
    parse_device_id,
)

from app.models import (
    DeviceCreate,
    ProbeResponse,
    DeviceResponse,
    DeviceSummaryResponse,
    ErrorResponse,
    StatusUpdate,
    DeviceStatus,
    DeviceType,
)
from app.services.device_service import (
    DeviceService,
    get_device_service,
)
from app.services.probe import simulate_device_probe
from app.auth import get_current_user, require_admin
from app.db.models import UserRow

router = APIRouter(prefix="/devices", tags=["devices"])
ServiceDependency = Annotated[DeviceService, Depends(get_device_service)]
DeviceIdPath = Annotated[str, Path(pattern=DEVICE_ID_PATH_PATTERN)]
logger = structlog.get_logger(__name__)


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "A device with this ID already exists.",
        }
    },
)
def create_device(payload: DeviceCreate, service: ServiceDependency, _admin: Annotated[UserRow, Depends(require_admin)]) -> DeviceResponse:
    logger.info("device_registration_requested")
    return service.create_device(payload)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
    service: ServiceDependency,
    _current_user: Annotated[UserRow, Depends(get_current_user)],
    status_filter: DeviceStatus | None = Query(default=None, alias="status"),
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
) -> list[DeviceResponse]:
    return service.list(
        status=status_filter,
        device_type=device_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=DeviceSummaryResponse)
def get_device_summary(service: ServiceDependency, _current_user: Annotated[UserRow, Depends(get_current_user)]) -> DeviceSummaryResponse:
    return service.get_device_summary()


@router.get("/{device_id}/probe", response_model=ProbeResponse)
async def probe_device(
    device_id: DeviceIdPath,
    service: ServiceDependency,
    _current_user: Annotated[UserRow, Depends(get_current_user)],
) -> dict[str, str | bool]:
    parsed_id = parse_device_id(device_id)
    service.get_device(parsed_id)
    return await simulate_device_probe(format_device_id(parsed_id))


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Device not found.",
        }
    },
)
def get_device(device_id: DeviceIdPath, service: ServiceDependency, _current_user: Annotated[UserRow, Depends(get_current_user)]) -> DeviceResponse:
    return service.get(parse_device_id(device_id))


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Device not found.",
        }
    },
)
def update_device_status(
    device_id: DeviceIdPath,
    payload: StatusUpdate,
    service: ServiceDependency,
    _admin: Annotated[UserRow, Depends(require_admin)],
) -> DeviceResponse:
    return service.update_status(parse_device_id(device_id), payload.status)