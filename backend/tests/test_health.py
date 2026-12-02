import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import Response

from app.api.routes.health import health_check


class HealthCheckTests(unittest.TestCase):
    def test_disconnected_database_returns_service_unavailable(self) -> None:
        response = Response()
        fake_mongo = SimpleNamespace(ping=AsyncMock(return_value=False))

        with patch("app.api.routes.health.mongo", fake_mongo):
            result = asyncio.run(health_check(response))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(result.status, "degraded")
        self.assertEqual(result.database, "disconnected")

    def test_connected_database_returns_success(self) -> None:
        response = Response()
        fake_mongo = SimpleNamespace(ping=AsyncMock(return_value=True))

        with patch("app.api.routes.health.mongo", fake_mongo):
            result = asyncio.run(health_check(response))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.database, "connected")


if __name__ == "__main__":
    unittest.main()
