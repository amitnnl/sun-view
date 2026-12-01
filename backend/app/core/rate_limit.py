"""Sliding-window rate limiter for sensitive authentication and payment endpoints."""

import asyncio
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import AppError

_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)
_LOCK = asyncio.Lock()


class RateLimitError(AppError):
    def __init__(self, retry_after_seconds: int = 60) -> None:
        super().__init__(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many requests. Please wait before retrying.",
            status_code=429,
            details={"retry_after_seconds": retry_after_seconds},
        )


def reset_rate_limiter() -> None:
    """Clear in-memory rate-limit buckets (for isolated tests)."""
    _BUCKETS.clear()


async def enforce_auth_rate_limit(request: Request) -> None:
    """Apply sliding-window per-IP rate limit on auth endpoints."""
    settings = get_settings()
    limit = settings.LOGIN_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = f"auth:{client_ip}:{request.url.path}"
    now = time.monotonic()
    window_start = now - 60.0

    async with _LOCK:
        bucket = _BUCKETS[key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(60 - (now - bucket[0])))
            raise RateLimitError(retry_after_seconds=retry_after)
        bucket.append(now)
