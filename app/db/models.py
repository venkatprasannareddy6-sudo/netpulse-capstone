from datetime import datetime
from uuid import UUID

from sqlalchemy import String, Uuid
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.db.database import Base


class SQLiteDateTime(TypeDecorator[datetime]):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> str | None:
        return value.isoformat() if value is not None else None

    def process_result_value(self, value: str | None, dialect: Dialect) -> datetime | None:
        return datetime.fromisoformat(value) if value is not None else None


class DeviceRow(Base):
    __tablename__ = "devices"

    device_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    device_type: Mapped[str] = mapped_column(String)
    ip_address: Mapped[str] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String)


class AlertRow(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[UUID] = mapped_column(Uuid)
    message: Mapped[str] = mapped_column(String)
    timestamp: Mapped[datetime] = mapped_column(SQLiteDateTime())