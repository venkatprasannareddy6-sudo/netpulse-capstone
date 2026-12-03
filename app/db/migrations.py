from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine

from app.db.models import AlertRow, DeviceRow
from app.device_ids import (
    FIRST_DEVICE_NUMBER,
    device_number,
    format_device_id,
    make_device_uuid,
)


def migrate_legacy_device_ids(engine: Engine) -> None:
    with engine.begin() as connection:
        device_ids = connection.execute(
            select(DeviceRow.device_id).order_by(DeviceRow.device_id)
        ).scalars().all()
        highest = max(
            (number for device_id in device_ids if (number := device_number(device_id)) is not None),
            default=FIRST_DEVICE_NUMBER - 1,
        )

        for old_id in device_ids:
            if device_number(old_id) is not None:
                continue
            highest += 1
            new_id = make_device_uuid(highest)
            connection.execute(
                update(DeviceRow)
                .where(DeviceRow.device_id == old_id)
                .values(device_id=new_id)
            )
            connection.execute(
                update(AlertRow)
                .where(AlertRow.device_id == old_id)
                .values(
                    device_id=new_id,
                    message=func.replace(
                        AlertRow.message, str(old_id), format_device_id(new_id)
                    ),
                )
            )