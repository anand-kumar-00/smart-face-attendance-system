"""Small per-process rate limiter for authentication and biometric writes."""

from collections import defaultdict, deque
from time import monotonic

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings


class SensitiveRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.events: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    async def dispatch(self, request, call_next):
        route = request.url.path
        rules = {
            "/api/auth/login": settings.rate_limit_login,
            "/api/auth/register": settings.rate_limit_login,
            "/api/faces/register": settings.rate_limit_sensitive,
            "/api/faces/recognize": settings.rate_limit_sensitive,
        }
        rule = rules.get(route)
        if route.startswith("/api/faces/"):
            rule = settings.rate_limit_sensitive
        if rule:
            try:
                count_text, period = rule.split("/", 1)
                limit = int(count_text)
                seconds = {"second": 1, "minute": 60, "hour": 3600}[period.rstrip("s")]
                if limit < 1:
                    raise ValueError
            except (ValueError, KeyError):
                raise RuntimeError("Invalid rate limit setting")
            now = monotonic()
            client = request.client.host if request.client else "unknown"
            key = (client, route)
            events = self.events[key]
            while events and events[0] <= now - seconds:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(seconds - (now - events[0])))
                return JSONResponse({"detail": "Too many requests"}, status_code=429,
                                    headers={"Retry-After": str(retry_after)})
            events.append(now)
        return await call_next(request)
