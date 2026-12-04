import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import engine
from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGES = (
    "[NetPulse Hands-on 7 DEMO] Alert 1",
    "[NetPulse Hands-on 7 DEMO] Alert 2",
    "[NetPulse Hands-on 7 DEMO] Alert 3",
    "[NetPulse Hands-on 7 DEMO] Alert 4",
)


def seed_alerts(session: Session) -> tuple[list[int], int]:
    devices = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id).limit(3)).all()
    if len(devices) < 3:
        raise ValueError("At least three devices are required to seed demo alerts.")
    existing = set(session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES))))
    inserted = []
    for index, message in enumerate(DEMO_MESSAGES):
        if message in existing:
            continue
        row = AlertRow(
            device_id=devices[(0, 0, 1, 2)[index]].device_id,
            message=message,
            timestamp=datetime.now(timezone.utc),
        )
        session.add(row)
        session.flush()
        inserted.append(row.id)
    return inserted, len(DEMO_MESSAGES) - len(inserted)


def cleanup_alerts(session: Session) -> int:
    result = session.execute(delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))
    return result.rowcount


def backup_database(database: Path) -> Path:
    if not database.is_file():
        raise FileNotFoundError(f"Database does not exist: {database}")
    backup = database.with_name(f"{database.name}.backup-{uuid4().hex}")
    with backup.open("xb"):
        pass
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(backup)) as target:
            source.backup(target)
    return backup


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up SQLite and seed or remove marked Hands-on 7 demo alerts.")
    parser.add_argument("--cleanup", action="store_true", help="Remove only the four marked demo alert messages.")
    args = parser.parse_args()
    database = Path.cwd() / "netpulse.db"
    backup = backup_database(database)
    print(f"SQLite backup: {backup}", flush=True)
    with Session(engine) as session, session.begin():
        if args.cleanup:
            removed = cleanup_alerts(session)
        else:
            inserted, skipped = seed_alerts(session)
    if args.cleanup:
        print(f"Removed {removed} marked demo alerts.")
    else:
        print(f"Inserted {len(inserted)} demo alerts (IDs: {inserted}); skipped {skipped}.")


if __name__ == "__main__":
    main()
