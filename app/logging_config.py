import logging
import sys
import traceback
from collections.abc import Mapping
from typing import Any

import structlog


SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
_HANDLER_MARKER = "_netpulse_json_handler"
_configured = False


def redact_sensitive_fields(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    for key in tuple(event_dict):
        if key.lower() in SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def safe_exception_traceback(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    exc_info = event_dict.pop("exc_info", None)
    if not exc_info:
        return event_dict

    if exc_info is True:
        exc_info = sys.exc_info()
    if not isinstance(exc_info, tuple) or len(exc_info) != 3:
        return event_dict

    exception_type, _, traceback_object = exc_info
    if exception_type is not None:
        event_dict["exception_type"] = exception_type.__name__
    if traceback_object is not None:
        event_dict["stack_trace"] = "\n".join(
            f"{frame.f_code.co_filename}:{line_number} in {frame.f_code.co_name}"
            for frame, line_number in traceback.walk_tb(traceback_object)
        )
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        logger = logging.getLogger("netpulse")
        for handler in logger.handlers:
            if getattr(handler, _HANDLER_MARKER, False):
                handler.setStream(sys.stderr)
        return

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            redact_sensitive_fields,
        ],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    logger = logging.getLogger("netpulse")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not any(getattr(handler, _HANDLER_MARKER, False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        setattr(handler, _HANDLER_MARKER, True)
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            redact_sensitive_fields,
            safe_exception_traceback,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _configured = True


def safe_device_fields(device_id: str) -> Mapping[str, str]:
    if 1 <= len(device_id) <= 64 and all(
        character.isascii()
        and (character.isalnum() or character in "_-")
        for character in device_id
    ):
        return {"device_id": device_id}
    return {}