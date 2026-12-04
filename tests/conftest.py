from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.auth import get_current_user, require_admin
from app.db.database import Base
import app.main


@pytest.fixture(autouse=True)
def database_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setattr(database, "engine", engine)
        monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
        monkeypatch.setattr(app.main, "engine", engine)

        test_admin = SimpleNamespace(
            id=1,
            username="test-admin",
            hashed_password="",
            role="admin",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
        app.main.app.dependency_overrides[get_current_user] = lambda: test_admin
        app.main.app.dependency_overrides[require_admin] = lambda: test_admin
        yield engine
    finally:
        app.main.app.dependency_overrides.clear()
        engine.dispose()