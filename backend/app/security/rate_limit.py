import logging
import os
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Optional

from fastapi import HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class InMemoryRateLimiter:
    def __init__(self, max_requests: int = 120, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def is_allowed(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True


class DistributedRateLimiter:
    """
    Uses Redis fixed-window atomic counter when REDIS_URL (or CELERY_BROKER_URL when
    USE_CELERY=true) is reachable, with automatic in-memory fallback for local/dev runs.
    """

    def __init__(self, max_requests: int = 120, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._fallback = InMemoryRateLimiter(max_requests, window_seconds)
        self._redis = self._init_redis()

    def _init_redis(self) -> Optional[object]:
        settings = get_settings()
        redis_url = os.environ.get("REDIS_URL") or (
            settings.CELERY_BROKER_URL if settings.USE_CELERY else ""
        )
        if not redis_url or not redis_url.startswith("redis"):
            return None
        try:
            import redis

            client = redis.Redis.from_url(redis_url, socket_connect_timeout=1.5)
            client.ping()
            return client
        except Exception as exc:
            logger.debug("Redis rate-limiter unavailable (%s); using in-memory fallback.", exc)
            return None

    def is_allowed(self, key: str) -> bool:
        if self._redis is not None:
            try:
                window_slot = int(time.time() // self.window_seconds)
                redis_key = f"rl:{key}:{window_slot}"
                count = self._redis.incr(redis_key)  # type: ignore[attr-defined]
                if count == 1:
                    self._redis.expire(redis_key, self.window_seconds)  # type: ignore[attr-defined]
                return count <= self.max_requests
            except Exception:
                pass
        return self._fallback.is_allowed(key)


_limiter = DistributedRateLimiter(
    max_requests=get_settings().RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/docs", "/openapi.json"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        scope = request.url.path.split("/")[1] if "/" in request.url.path else ""
        if not _limiter.is_allowed(f"{client_ip}:{scope}"):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again shortly.",
            )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'"
        )
        return response
