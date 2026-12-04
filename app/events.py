from datetime import datetime, timezone

import structlog

from app.logging_config import safe_device_fields
from app.models import AlertResponse
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger("netpulse")


def create_offline_alert(
    repository: DeviceRepository, device_id: str
) -> AlertResponse:
    alert = AlertResponse(
        device_id=device_id,
        message=f"Device {device_id} transitioned from online to offline.",
        timestamp=datetime.now(timezone.utc),
    )
    saved_alert = repository.save_alert(alert)
    logger.info("offline_alert_created", **safe_device_fields(device_id))
    return saved_alert
