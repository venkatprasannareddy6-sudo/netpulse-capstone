from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.middleware.cors import CORSMiddleware
import structlog

from app.db.database import Base, engine
from app.db import models as db_models  # Registers ORM tables in Base.metadata.
from app.logging_config import configure_logging, safe_device_fields
from app.routes.devices import create_devices_router
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.config import CORS_ORIGINS
from app.request_id import RequestTracingMiddleware
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    Base.metadata.create_all(bind=getattr(api.state, "database_engine", engine))
    yield


api = FastAPI(title="NetPulse Network Monitoring API", lifespan=lifespan)
api.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
api.include_router(create_devices_router())
api.include_router(analytics_router)
api.include_router(auth_router)
logger = structlog.get_logger("netpulse")


@api.exception_handler(RequestValidationError)
async def validation_handler(request: Request, error: RequestValidationError):
    if request.url.path == "/auth/login":
        return JSONResponse(status_code=422, content={"detail": "Invalid login request."})
    return await request_validation_exception_handler(request, error)


@api.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "device_already_exists",
        error_type=type(error).__name__,
        **safe_device_fields(str(error)),
    )
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": f"Device {error} already exists."},
    )


@api.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, error: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "device_not_found",
        error_type=type(error).__name__,
        **safe_device_fields(str(error)),
    )
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": f"Device {error} not found."},
    )


@api.get("/health")
def health() -> dict:
    return {"status": "ok"}


app = RequestTracingMiddleware(api)
