from datetime import datetime, timezone

from sqlalchemy import select

from app.db.database import Base, SessionLocal, engine
from app.db.models import UserRow
from app.security import hash_password


DEMO_USERS = (
    ("admin", "DEMO_ADMIN_PASSWORD", "admin"),
    ("viewer", "DEMO_VIEWER_PASSWORD", "viewer"),
)


def seed_demo_users(session) -> tuple[int, int]:
    inserted = 0
    skipped = 0

    for username, env_name, role in DEMO_USERS:
        existing = session.scalar(select(UserRow).where(UserRow.username == username))
        if existing is not None:
            skipped += 1
            continue

        import os
        password = os.getenv(env_name)
        if not password or len(password) < 12:
            raise RuntimeError(f"Set {env_name} in ignored .env with at least 12 characters")

        session.add(
            UserRow(
                username=username,
                hashed_password=hash_password(password),
                role=role,
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
        )
        inserted += 1

    return inserted, skipped


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        inserted, skipped = seed_demo_users(session)
    print(f"Seed complete: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
