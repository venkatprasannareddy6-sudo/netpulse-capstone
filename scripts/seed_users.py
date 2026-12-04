import os
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ROOT
from app.db.database import Base, engine, get_session
from app.db.models import UserRow
from app.security import hash_password


def seed_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    passwords = (admin_password, viewer_password)
    if any(len(value) < 12 or value.startswith("replace-with-") for value in passwords):
        raise ValueError("Both demo passwords must be private values of at least 12 characters.")
    if admin_password == viewer_password:
        raise ValueError("Use different passwords for the admin and viewer.")
    created = 0
    for username, role, password in (
        ("admin", "admin", admin_password),
        ("viewer", "viewer", viewer_password),
    ):
        existing = session.scalar(select(UserRow).where(UserRow.username == username))
        if existing is None:
            session.add(UserRow(username=username, role=role, hashed_password=hash_password(password), is_active=True))
            created += 1
    return created, 2 - created


def main() -> None:
    admin_password = os.environ.get("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.environ.get("DEMO_VIEWER_PASSWORD", "")
    if not admin_password or not viewer_password:
        raise SystemExit(f"Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD privately in {ROOT / '.env'} first.")
    Base.metadata.create_all(bind=engine)
    with contextmanager(get_session)() as session:
        created, skipped = seed_users(session, admin_password, viewer_password)
    print(f"Created {created} users; skipped {skipped} existing users.")


if __name__ == "__main__":
    main()
