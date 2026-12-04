from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory(prefix="netpulse-crud-") as directory:
        database = Path(directory) / "demo.db"
        engine = create_engine(f"sqlite:///{database}")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session, session.begin():
                device = DeviceRow(
                    device_id="DEMO-1",
                    name="Demo Router",
                    device_type="router",
                    ip_address="192.0.2.1",
                    status="online",
                )
                session.add(device)
                session.flush()
                print(f"Create: added {device.device_id}.")

                found = session.scalar(
                    select(DeviceRow).where(DeviceRow.device_id == "DEMO-1")
                )
                if found is None:
                    raise RuntimeError("Demo device was not found after creation")
                print(f"Read: {found.device_id} is {found.status}.")

                found.status = "offline"
                session.flush()
                print(f"Update: {found.device_id} is now {found.status}.")

                session.delete(found)
                session.flush()
                print(f"Delete: {found.device_id} removed from the temporary database.")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
