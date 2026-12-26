"""Marks a row as "an AI request is running", so that a double click cannot pay for two.

A claim expires, because the server may stop in the middle of a request.
"""
from datetime import datetime, timedelta

from app.core.config import get_settings
from app.db.base import utcnow

PENDING, DONE, FAILED = "pending", "done", "failed"


def is_running(status: str | None, started_at: datetime | None) -> bool:
    settings = get_settings()
    longest = (settings.ai_timeout_seconds + 10) * (settings.ai_max_retries + 1)
    return status == PENDING and started_at is not None and utcnow() - started_at < timedelta(seconds=longest)


def visible_status(status: str | None, started_at: datetime | None) -> str | None:
    """A claim that expired is shown as failed, so the user can try again."""
    return FAILED if status == PENDING and not is_running(status, started_at) else status
