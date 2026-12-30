"""Sliding-window rate limiter supporting in-memory (dev/test) and Redis backends."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._redis = None
        self._redis_checked = False

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        settings = get_settings()
        if settings.redis_url:
            try:
                import redis

                client = redis.Redis.from_url(settings.redis_url, socket_timeout=1.0, decode_responses=True)
                client.ping()
                self._redis = client
                logger.info("Rate limiter connected to Redis")
            except Exception as exc:
                logger.warning("Redis unavailable for rate limiting; using in-memory fallback: %s", type(exc).__name__)
        return self._redis

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return True, 0

        r = self._get_redis()
        if r is not None:
            try:
                redis_key = f"cf:rl:{key}"
                now = time.time()
                pipe = r.pipeline()
                pipe.zremrangebyscore(redis_key, 0, now - window_seconds)
                pipe.zcard(redis_key)
                pipe.zadd(redis_key, {f"{now}:{time.monotonic_ns()}": now})
                pipe.expire(redis_key, window_seconds + 5)
                results = pipe.execute()
                count = int(results[1])
                if count >= limit:
                    return False, window_seconds
                return True, 0
            except Exception:
                # Fall through to in-memory if Redis hiccups
                pass

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = RateLimiter()
