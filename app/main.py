from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import re
import time
import traceback
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import structlog
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

import app.db.models
from app.db.database import Base, engine
from app.db.migrations import migrate_legacy_device_ids
from app.device_ids import format_device_id
from app.logging_config import configure_logging
from app.routes.alerts import router as alerts_router
from app.routes.auth import router as auth_router
from app.routes.analytics import router as analytics_router
from app.routes.devices import router as devices_router
from app.routes.health import router as health_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError
from app.config import CORS_ORIGINS

_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")
logger = structlog.get_logger(__name__)


def _safe_stack_trace(error: Exception) -> str:
	return "\n".join(
		f'File "{frame.filename}", line {frame.lineno}, in {frame.name}'
		for frame in traceback.extract_tb(error.__traceback__)
	)

@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
	configure_logging()
	Base.metadata.create_all(bind=engine)
	migrate_legacy_device_ids(engine)
	yield


app = FastAPI(title="NetPulse API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.middleware("http")
async def request_id_middleware(
	request: Request, call_next: RequestResponseEndpoint
) -> Response:
	structlog.contextvars.clear_contextvars()
	request_id = request.headers.get("X-Request-ID", "")
	if _REQUEST_ID_PATTERN.fullmatch(request_id) is None:
		request_id = uuid4().hex
	structlog.contextvars.bind_contextvars(request_id=request_id)
	started_at = time.perf_counter()
	status_code = 500
	try:
		response = await call_next(request)
		response.headers["X-Request-ID"] = request_id
		status_code = response.status_code
		return response
	except Exception as error:
		logger.exception(
			"request_failed",
			error_type=type(error).__name__,
			stack_trace=_safe_stack_trace(error),
		)
		raise
	finally:
		try:
			route = request.scope.get("route")
			path = getattr(route, "path", None) or request.url.path
			logger.info(
				"request_completed",
				method=request.method,
				path=path,
				status_code=status_code,
				duration_ms=(time.perf_counter() - started_at) * 1000,
			)
		finally:
			structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
	_request: Request, _error: DeviceAlreadyExistsError
) -> JSONResponse:
	logger.warning(
		"domain_error",
		error_type=type(_error).__name__,
		device_id=format_device_id(_error.device_id),
	)
	return JSONResponse(
		status_code=409,
		content={"detail": "Device already exists"},
	)


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
	_request: Request, _error: DeviceNotFoundError
) -> JSONResponse:
	logger.warning(
		"domain_error",
		error_type=type(_error).__name__,
		device_id=format_device_id(_error.device_id),
	)
	return JSONResponse(
		status_code=404,
		content={"detail": "Device not found"},
	)


app.include_router(auth_router)
app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(analytics_router)
app.include_router(health_router)