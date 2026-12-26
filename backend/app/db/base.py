"""Declarative base and column helpers shared by all models."""
import json
from datetime import UTC, datetime

from sqlalchemy import Text
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    pass


class JsonText(TypeDecorator):
    """JSON kept in a TEXT column, the format the existing database already uses."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else json.dumps(value)

    def process_result_value(self, value, dialect):
        return json.loads(value) if value else None


def utcnow() -> datetime:
    """Naive UTC, matching the existing DATETIME columns."""
    return datetime.now(UTC).replace(tzinfo=None)
