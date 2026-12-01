import unittest
import asyncio
from types import SimpleNamespace
from unittest.mock import patch

from app.middleware.rate_limit import SensitiveRateLimitMiddleware


class SensitiveRateLimitTests(unittest.TestCase):
    def test_repeated_login_requests_are_limited(self):
        from app.middleware import rate_limit

        middleware = SensitiveRateLimitMiddleware(lambda scope, receive, send: None)
        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "2/minute"
        try:
            request = SimpleNamespace(url=SimpleNamespace(path="/api/auth/login"),
                                      client=SimpleNamespace(host="127.0.0.1"))
            async def next_response(_request):
                return SimpleNamespace(status_code=200)
            first = asyncio.run(middleware.dispatch(request, next_response))
            second = asyncio.run(middleware.dispatch(request, next_response))
            limited = asyncio.run(middleware.dispatch(request, next_response))
            self.assertEqual(first.status_code, 200)
            self.assertEqual(second.status_code, 200)
            self.assertEqual(limited.status_code, 429)
            self.assertIn("Retry-After", limited.headers)
        finally:
            rate_limit.settings.rate_limit_login = previous


if __name__ == "__main__":
    unittest.main()
