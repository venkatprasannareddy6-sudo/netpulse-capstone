from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil

from sqlalchemy import select

from app.db.database import Base, SessionLocal, engine
from app.db.models import AlertRow, DeviceRow

DEMO_MESSAGE = "DEMO: repeated network connectivity alert"


def seed_demo_alerts(session) -> tuple[int, int, str]:
    backup_path = ""
    if Path(engine.url.database).is_absolute():
        database_path = Path(engine.url.database)
    else:
        database_path = Path.cwd() / str(engine.url.database)

    if database_path.exists():
        backup_path = str(database_path.with_suffix(database_path.suffix + ".alert-demo.backup"))
        shutil.copy2(database_path, backup_path)

    offline_devices = session.scalars(
        select(DeviceRow).where(DeviceRow.status == "offline").order_by(DeviceRow.device_id)
    ).all()

    if not offline_devices:
        return 0, 0, backup_path

    now = datetime.now(timezone.utc)
    inserted = 0
    skipped = 0

    for index, device in enumerate(offline_devices[:4]):
        message = DEMO_MESSAGE if index == 0 else f"DEMO: offline device alert for {device.name}"
        existing = session.scalar(
            select(AlertRow).where(
                AlertRow.device_id == device.device_id,
                AlertRow.message == message,
            )
        )
        if existing is not None:
            skipped += 1
            continue
        session.add(
            AlertRow(
                device_id=device.device_id,
                message=message,
                timestamp=now - timedelta(minutes=index + 1),
            )
        )
        inserted += 1

    repeated_device = offline_devices[0]
    repeated_message = f"DEMO: second connectivity alert for {repeated_device.name}"
    existing = session.scalar(
        select(AlertRow).where(
            AlertRow.device_id == repeated_device.device_id,
            AlertRow.message == repeated_message,
        )
    )
    if existing is None:
        session.add(
            AlertRow(
                device_id=repeated_device.device_id,
                message=repeated_message,
                timestamp=now,
            )
        )
        inserted += 1
    else:
        skipped += 1

    return inserted, skipped, backup_path


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        inserted, skipped, backup_path = seed_demo_alerts(session)
    print(f"Seed complete: inserted={inserted}, skipped={skipped}")
    if backup_path:
        print(f"Backup: {backup_path}")


if __name__ == "__main__":
    main()
