"""A small in-memory rate limiter for the credential endpoints.

State is per process. Behind several workers, replace it with a shared store such as Redis.
"""
import time
from collections import deque
from threading import Lock

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


MAX_TRACKED_CLIENTS = 10_000


class RateLimit:
    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def __call__(self, request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        header = get_settings().client_ip_header
        key = (header and request.headers.get(header)) or (request.client.host if request.client else "unknown")
        now = time.monotonic()
        with self._lock:
            if key not in self._hits and len(self._hits) >= MAX_TRACKED_CLIENTS:
                self._make_room(now)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry = int(self.window - (now - hits[0])) + 1
                raise AppError(
                    429, "Too many attempts. Please wait a minute and try again.",
                    headers={"Retry-After": str(retry)},
                )
            hits.append(now)

    def _make_room(self, now: float) -> None:
        """Forget clients whose window has passed, then the quietest ones, never everyone."""
        self._hits = {k: h for k, h in self._hits.items() if h and h[-1] > now - self.window}
        if len(self._hits) >= MAX_TRACKED_CLIENTS:
            quietest = sorted(self._hits, key=lambda k: len(self._hits[k]))
            for key in quietest[:MAX_TRACKED_CLIENTS // 10]:
                del self._hits[key]
