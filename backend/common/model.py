from datetime import UTC, datetime

from sqlalchemy.orm import DeclarativeBase


class ModelBase(DeclarativeBase):
    pass


def utc_now() -> datetime:
    return datetime.now(UTC)


def in_utc(value: datetime) -> datetime:
    # SQLite omits the offset when it returns a DateTime column.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
