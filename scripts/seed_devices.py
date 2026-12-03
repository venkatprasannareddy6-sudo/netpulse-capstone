from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService

DEMO_DEVICES = (
    DeviceCreate(
        name="Cisco-Core-Router-01",
        device_type="router",
        ip_address="192.168.60.11",
        status="online",
    ),
    DeviceCreate(
        name="Branch-Router-02",
        device_type="router",
        ip_address="192.168.60.12",
        status="offline",
    ),
    DeviceCreate(
        name="Office-Router-03",
        device_type="router",
        ip_address="192.168.60.13",
        status="online",
    ),
    DeviceCreate(
        name="Edge-Router-04",
        device_type="router",
        ip_address="192.168.60.14",
        status="online",
    ),
    DeviceCreate(
        name="Lab-Router-05",
        device_type="router",
        ip_address="192.168.60.15",
        status="offline",
    ),
    DeviceCreate(
        name="Cisco-Edge-Switch-01",
        device_type="switch",
        ip_address="10.20.60.21",
        status="online",
    ),
    DeviceCreate(
        name="Floor-Switch-02",
        device_type="switch",
        ip_address="10.20.60.22",
        status="online",
    ),
    DeviceCreate(
        name="Branch-Switch-03",
        device_type="switch",
        ip_address="10.20.60.23",
        status="offline",
    ),
    DeviceCreate(
        name="Lab-Switch-04",
        device_type="switch",
        ip_address="10.20.60.24",
        status="online",
    ),
    DeviceCreate(
        name="Access-Switch-05",
        device_type="switch",
        ip_address="10.20.60.25",
        status="online",
    ),
    DeviceCreate(
        name="App-Server-01",
        device_type="server",
        ip_address="172.16.60.31",
        status="online",
    ),
    DeviceCreate(
        name="Database-Server-02",
        device_type="server",
        ip_address="172.16.60.32",
        status="online",
    ),
    DeviceCreate(
        name="Backup-Server-03",
        device_type="server",
        ip_address="172.16.60.33",
        status="offline",
    ),
    DeviceCreate(
        name="File-Server-04",
        device_type="server",
        ip_address="172.16.60.34",
        status="online",
    ),
    DeviceCreate(
        name="Monitoring-Server-05",
        device_type="server",
        ip_address="172.16.60.35",
        status="online",
    ),
)


def seed_demo_devices(session: Session) -> tuple[int, int]:
    existing_rows = session.scalars(select(DeviceRow)).all()
    existing_names = {row.name for row in existing_rows}
    existing_ips = {row.ip_address for row in existing_rows}
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    inserted = 0
    skipped = 0

    for device in DEMO_DEVICES:
        ip_address = str(device.ip_address)
        if device.name in existing_names or ip_address in existing_ips:
            skipped += 1
            continue

        service.create_device(device)
        existing_names.add(device.name)
        existing_ips.add(ip_address)
        inserted += 1

    return inserted, skipped


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        inserted, skipped = seed_demo_devices(session)
    print(f"Seed complete: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()