"""Shared sliding-window rate limits for authentication and biometric endpoints."""

import asyncio
import hashlib
import hmac
import math
from collections import defaultdict, deque
from secrets import token_hex
from time import monotonic

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings


class RateLimitUnavailable(Exception):
    """Raised when the configured limiter cannot safely evaluate a request."""


class InMemoryRateLimitStore:
    """Development-only sliding window; never selected in production."""

    def __init__(self):
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self.lock = asyncio.Lock()

    async def check(self, key: str, limit: int, window_ms: int) -> tuple[bool, int]:
        now = monotonic()
        window_seconds = window_ms / 1000
        async with self.lock:
            events = self.events[key]
            while events and events[0] <= now - window_seconds:
                events.popleft()
            if len(events) >= limit:
                retry_seconds = max(1, math.ceil(window_seconds - (now - events[0])))
                return False, retry_seconds
            events.append(now)
            return True, 0


class RedisRateLimitStore:
    """Redis sorted-set sliding window updated atomically by a Lua script."""

    _SCRIPT = """
local time = redis.call('TIME')
local now = (tonumber(time[1]) * 1000) + math.floor(tonumber(time[2]) / 1000)
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local cutoff = now - window
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', cutoff)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  local retry = window - (now - tonumber(oldest[2]))
  return {0, math.max(1, retry)}
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return {1, 0}
"""

    def __init__(self, client):
        self.client = client

    async def check(self, key: str, limit: int, window_ms: int) -> tuple[bool, int]:
        try:
            allowed, retry_ms = await self.client.eval(
                self._SCRIPT,
                1,
                key,
                window_ms,
                limit,
                token_hex(16),
            )
            return bool(int(allowed)), math.ceil(int(retry_ms) / 1000)
        except Exception:
            # Do not include driver exceptions: they can contain connection details.
            raise RateLimitUnavailable from None

    async def close(self):
        await self.client.aclose()


class SharedRateLimiter:
    def __init__(
        self,
        environment: str | None = None,
        redis_url: str | None = None,
        key_secret: str | None = None,
    ):
        self._environment = environment if environment is not None else settings.app_env
        selected_url = redis_url if redis_url is not None else settings.rate_limit_redis_url
        self._redis_url = (selected_url or "").strip()
        stable_secret = settings.jwt_secret or self._redis_url or settings.jwt_signing_secret
        self._key_secret = (key_secret or stable_secret).encode("utf-8")
        self._store = (
            InMemoryRateLimitStore()
            if self._environment != "production" and not self._redis_url
            else None
        )

    async def connect(self):
        if not self._redis_url:
            if self._environment == "production":
                raise RuntimeError("Shared rate-limit storage is required in production")
            self._store = InMemoryRateLimitStore()
            return

        client = None
        try:
            from redis.asyncio import Redis

            client = Redis.from_url(
                self._redis_url,
                decode_responses=False,
                socket_connect_timeout=2,
                socket_timeout=2,
                health_check_interval=30,
            )
            await client.ping()
            self._store = RedisRateLimitStore(client)
        except BaseException as error:
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass
            self._store = None
            if not isinstance(error, Exception):
                raise
            raise RuntimeError("Shared rate-limit storage is unavailable") from None

    async def close(self):
        store, self._store = self._store, None
        if isinstance(store, RedisRateLimitStore):
            await store.close()

    async def check(
        self,
        client_address: str,
        route: str,
        limit: int,
        window_ms: int,
    ) -> tuple[bool, int]:
        if self._store is None:
            raise RateLimitUnavailable
        identity = hmac.new(
            self._key_secret,
            f"{client_address}:{route}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        key = f"smart-attendance:rate-limit:{identity}"
        return await self._store.check(key, limit, window_ms)


def _parse_rule(rule: str) -> tuple[int, int]:
    try:
        count_text, period = rule.split("/", 1)
        count = int(count_text)
        seconds = {"second": 1, "minute": 60, "hour": 3600}[period.rstrip("s")]
        if count < 1:
            raise ValueError
        return count, seconds * 1000
    except (AttributeError, TypeError, ValueError, KeyError):
        raise RuntimeError("Invalid rate limit setting") from None


rate_limiter = SharedRateLimiter()


class SensitiveRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limiter: SharedRateLimiter | None = None):
        super().__init__(app)
        self.limiter = limiter or rate_limiter

    async def dispatch(self, request, call_next):
        route = request.url.path
        prefix = settings.api_prefix.rstrip("/")
        auth_prefix = f"{prefix}/auth"
        faces_prefix = f"{prefix}/faces/"
        rules = {
            f"{auth_prefix}/login": settings.rate_limit_login,
            f"{auth_prefix}/register": settings.rate_limit_login,
        }
        rule = rules.get(route)
        if route.startswith(faces_prefix):
            rule = settings.rate_limit_sensitive

        if rule:
            limit, window_ms = _parse_rule(rule)
            client_address = request.client.host if request.client else "unknown"
            try:
                allowed, retry_after = await self.limiter.check(
                    client_address,
                    route,
                    limit,
                    window_ms,
                )
            except RateLimitUnavailable:
                return JSONResponse(
                    {"detail": "Rate limiting service unavailable"},
                    status_code=503,
                )
            if not allowed:
                return JSONResponse(
                    {"detail": "Too many requests"},
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                )
        return await call_next(request)
