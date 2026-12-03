"""In-memory sliding-window per-role / per-IP rate limiter."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.db.models import UserRole

ROLE_RPM_LIMITS: dict[str, int] = {
    "anonymous": 30,
    UserRole.CLIENT.value: 120,
    UserRole.MODERATOR.value: 240,
    UserRole.ADMIN.value: 300,
    UserRole.DEVELOPER.value: 240,
}


class SlidingWindowRateLimiter:
    """Thread/async-safe per-process sliding window rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def enforce_ip_rate_limit(request: Request, bucket_name: str = "anon", limit: int = 30) -> None:
    """Apply sliding-window limit keyed by client IP and bucket."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"{bucket_name}:{client_ip}", limit=limit)
