import re
import sys
from contextlib import contextmanager
from pathlib import Path

import structlog
from sqlalchemy.orm import Session

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.db import models as db_models  # Registers ORM tables in Base.metadata.
from app.db.database import Base, engine, get_session
from app.logging_config import configure_logging
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


DEMO_DEVICES = (
    ("Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
    ("Branch-Router-02", "router", "192.168.60.12", "offline"),
    ("Office-Router-03", "router", "192.168.60.13", "online"),
    ("Edge-Router-04", "router", "192.168.60.14", "online"),
    ("Lab-Router-05", "router", "192.168.60.15", "offline"),
    ("Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
    ("Floor-Switch-02", "switch", "10.20.60.22", "online"),
    ("Branch-Switch-03", "switch", "10.20.60.23", "offline"),
    ("Lab-Switch-04", "switch", "10.20.60.24", "online"),
    ("Access-Switch-05", "switch", "10.20.60.25", "online"),
    ("App-Server-01", "server", "172.16.60.31", "online"),
    ("Database-Server-02", "server", "172.16.60.32", "online"),
    ("Backup-Server-03", "server", "172.16.60.33", "offline"),
    ("File-Server-04", "server", "172.16.60.34", "online"),
    ("Monitoring-Server-05", "server", "172.16.60.35", "online"),
)


def _device_id(name: str) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")
    return f"DEMO-{slug}"


def seed_demo_devices(session: Session) -> tuple[int, int]:
    repository = SQLAlchemyDeviceRepository(session)
    service = DeviceService(repository)
    existing_devices = repository.list_devices()
    known_ids = {device.device_id.casefold() for device in existing_devices}
    known_names = {device.name.casefold() for device in existing_devices}
    known_addresses = {str(device.ip_address) for device in existing_devices}
    inserted = 0
    skipped = 0

    for name, device_type, ip_address, status in DEMO_DEVICES:
        device_id = _device_id(name)
        if (
            device_id.casefold() in known_ids
            or name.casefold() in known_names
            or ip_address in known_addresses
        ):
            skipped += 1
            continue

        service.register(
            DeviceCreate(
                device_id=device_id,
                name=name,
                device_type=device_type,
                ip_address=ip_address,
                status=status,
            )
        )
        known_ids.add(device_id.casefold())
        known_names.add(name.casefold())
        known_addresses.add(ip_address)
        inserted += 1

    return inserted, skipped


def main() -> None:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    with contextmanager(get_session)() as session:
        inserted, skipped = seed_demo_devices(session)
    print(f"Inserted {inserted} demo devices; skipped {skipped}.")


if __name__ == "__main__":
    main()