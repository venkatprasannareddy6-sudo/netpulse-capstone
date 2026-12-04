from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from scripts.seed_devices import DEMO_DEVICES, seed_demo_devices


def test_seed_dataset_has_the_exact_fifteen_rows() -> None:
    assert DEMO_DEVICES == (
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


def test_seed_is_idempotent_and_preserves_existing_device(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as session:
            session.add(
                DeviceRow(
                    device_id="existing-uuid-style-id",
                    name="Cisco-Core-Router-01",
                    device_type="router",
                    ip_address="192.168.60.99",
                    status="offline",
                )
            )
            session.commit()

        with Session(engine) as session:
            assert seed_demo_devices(session) == (14, 1)
            session.commit()

        with Session(engine) as session:
            assert seed_demo_devices(session) == (0, 15)
            repository = SQLAlchemyDeviceRepository(session)
            devices = repository.list_devices()
            existing = repository.get_device("existing-uuid-style-id")

        assert len(devices) == 15
        assert existing is not None
        assert existing.name == "Cisco-Core-Router-01"
        assert str(existing.ip_address) == "192.168.60.99"
        assert existing.status == "offline"
    finally:
        engine.dispose()