import asyncio
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.middleware.rate_limit import (
    InMemoryRateLimitStore,
    MongoRateLimitStore,
    RateLimitUnavailable,
    RedisRateLimitStore,
    SharedRateLimiter,
    SensitiveRateLimitMiddleware,
)


class AtomicFakeRedis:
    """Shared, atomic test double for the Redis EVAL interface."""

    def __init__(self):
        self.events = {}
        self.now_ms = 0
        self.lock = asyncio.Lock()
        self.fail = False
        self.scripts = []

    async def eval(self, script, key_count, key, window_ms, limit, member):
        if self.fail:
            raise ConnectionError("private test failure")
        self.scripts.append(script)
        async with self.lock:
            events = [
                score for score, _member in self.events.get(key, [])
                if score > self.now_ms - int(window_ms)
            ]
            if len(events) >= int(limit):
                retry = int(window_ms) - (self.now_ms - min(events))
                self.events[key] = [(score, value) for score, value in self.events[key]
                                    if score > self.now_ms - int(window_ms)]
                return [0, max(1, retry)]
            events.append(self.now_ms)
            self.events[key] = [(score, value) for score, value in self.events.get(key, [])
                                if score > self.now_ms - int(window_ms)]
            self.events[key].append((self.now_ms, member))
            return [1, 0]


class AtomicFakeMongoCollection:
    """Shared, atomic test double for the MongoDB update pipeline."""

    def __init__(self):
        self.documents = {}
        self.now = datetime.now(timezone.utc)
        self.lock = asyncio.Lock()
        self.fail = False
        self.indexes = []

    def __bool__(self):
        raise AssertionError("Collection truthiness must not be evaluated")

    async def create_index(self, field, **options):
        self.indexes.append((field, options))

    async def find_one_and_update(self, query, pipeline, **options):
        if self.fail:
            raise ConnectionError("private test failure")
        cutoff = pipeline[0]["$set"]["events"]["$filter"]["cond"]["$gt"][1]
        window_ms = cutoff["$subtract"][1]
        event_condition = pipeline[1]["$set"]["events"]["$cond"]
        limit = event_condition[0]["$lt"][1]
        member = event_condition[1]["$concatArrays"][1][0]["id"]

        async with self.lock:
            events = [
                event
                for event in self.documents.get(query["_id"], {}).get("events", [])
                if event["occurred_at"] > self.now - timedelta(milliseconds=window_ms)
            ]
            if len(events) < limit:
                events.append({"id": member, "occurred_at": self.now})
            document = {
                "_id": query["_id"],
                "events": events,
                "expires_at": self.now + timedelta(milliseconds=window_ms),
            }
            self.documents[query["_id"]] = document
            return deepcopy(document)


class SensitiveRateLimitTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.redis = AtomicFakeRedis()
        self.limiter = SharedRateLimiter(
            environment="testing",
            redis_url="rediss://user:password@redis.example.org:6380/0",
            key_secret="test-key-secret",
        )
        self.limiter._store = RedisRateLimitStore(self.redis)
        self.middleware = SensitiveRateLimitMiddleware(None, limiter=self.limiter)
        self.request = SimpleNamespace(
            url=SimpleNamespace(path="/api/auth/login"),
            client=SimpleNamespace(host="127.0.0.1"),
        )

    async def dispatch(self, middleware=None):
        async def next_response(_request):
            return SimpleNamespace(status_code=200)

        return await (middleware or self.middleware).dispatch(self.request, next_response)

    async def test_requests_below_limit_pass_and_excess_requests_keep_429_response(self):
        from app.middleware import rate_limit

        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "2/minute"
        try:
            first = await self.dispatch()
            second = await self.dispatch()
            limited = await self.dispatch()
        finally:
            rate_limit.settings.rate_limit_login = previous

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.body, b'{"detail":"Too many requests"}')
        self.assertEqual(limited.headers["Retry-After"], "60")
        self.assertIn("redis.call('ZADD'", self.redis.scripts[0])
        self.assertIn("redis.call('TIME')", self.redis.scripts[0])

    async def test_independent_workers_share_the_same_redis_limit(self):
        from app.middleware import rate_limit

        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "2/minute"
        other_limiter = SharedRateLimiter(
            environment="testing",
            redis_url="rediss://user:password@redis.example.org:6380/0",
            key_secret="test-key-secret",
        )
        other_limiter._store = RedisRateLimitStore(self.redis)
        other_middleware = SensitiveRateLimitMiddleware(None, limiter=other_limiter)
        try:
            first = await self.dispatch()
            second = await self.dispatch(other_middleware)
            third = await self.dispatch()
        finally:
            rate_limit.settings.rate_limit_login = previous

        self.assertEqual([first.status_code, second.status_code, third.status_code], [200, 200, 429])

    async def test_concurrent_requests_are_admitted_atomically(self):
        from app.middleware import rate_limit

        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "5/minute"
        middlewares = [
            self.middleware,
            SensitiveRateLimitMiddleware(
                None,
                limiter=SharedRateLimiter(
                    environment="testing",
                    redis_url="rediss://user:password@redis.example.org:6380/0",
                    key_secret="test-key-secret",
                ),
            ),
        ]
        middlewares[1].limiter._store = RedisRateLimitStore(self.redis)
        try:
            responses = await asyncio.gather(*[
                self.dispatch(middlewares[index % 2]) for index in range(20)
            ])
        finally:
            rate_limit.settings.rate_limit_login = previous

        self.assertEqual(sum(response.status_code == 200 for response in responses), 5)
        self.assertEqual(sum(response.status_code == 429 for response in responses), 15)

    async def test_expired_window_allows_a_new_request(self):
        first = await self.limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000)
        blocked = await self.limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000)
        self.redis.now_ms = 60_000
        after_expiration = await self.limiter.check(
            "127.0.0.1", "/api/auth/login", 1, 60_000
        )
        self.assertEqual(first, (True, 0))
        self.assertFalse(blocked[0])
        self.assertEqual(after_expiration, (True, 0))

    async def test_storage_failure_fails_closed_with_503(self):
        self.redis.fail = True
        response = await self.dispatch()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.body, b'{"detail":"Rate limiting service unavailable"}')
        self.assertNotIn(b"127.0.0.1", response.body)

    async def test_redis_store_wraps_errors_without_disclosing_them(self):
        self.redis.fail = True
        with self.assertRaises(RateLimitUnavailable):
            await self.limiter.check("192.0.2.15", "/api/auth/login", 1, 1000)

    async def test_local_development_uses_in_process_store_only_without_redis_url(self):
        local = SharedRateLimiter(environment="development", redis_url=None)
        self.assertIsInstance(local._store, InMemoryRateLimitStore)
        self.assertEqual(await local.check("127.0.0.1", "/api/auth/login", 1, 60_000), (True, 0))
        self.assertEqual(
            await local.check("127.0.0.1", "/api/auth/login", 1, 60_000),
            (False, 60),
        )

    async def test_face_endpoints_keep_the_existing_sensitive_limit(self):
        from app.middleware import rate_limit

        previous = rate_limit.settings.rate_limit_sensitive
        rate_limit.settings.rate_limit_sensitive = "1/minute"
        request = self.request
        request.url.path = "/api/faces/recognize"
        try:
            first = await self.dispatch()
            second = await self.dispatch()
        finally:
            rate_limit.settings.rate_limit_sensitive = previous
            request.url.path = "/api/auth/login"
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    async def test_public_registration_keeps_the_login_rate_limit(self):
        from app.middleware import rate_limit

        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "1/minute"
        request = self.request
        request.url.path = "/api/auth/register"
        try:
            first = await self.dispatch()
            second = await self.dispatch()
        finally:
            rate_limit.settings.rate_limit_login = previous
            request.url.path = "/api/auth/login"
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)


class RateLimitConfigurationTests(unittest.TestCase):
    def test_production_can_use_shared_mongodb_without_redis(self):
        configured = Settings(
            app_env="production",
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
            admin_email="admin@example.org",
            admin_password="Long-enough-admin-password!",
            client_url="https://attendance.example.org",
        )
        self.assertIsNone(configured.rate_limit_redis_url)

    def test_production_requires_tls_redis_url(self):
        with self.assertRaisesRegex(ValueError, "TLS"):
            Settings(app_env="production", rate_limit_redis_url="redis://redis.example.org:6379/0")

    def test_invalid_redis_configuration_does_not_echo_credentials(self):
        with self.assertRaises(ValueError) as raised:
            Settings(
                app_env="production",
                rate_limit_redis_url="rediss://private-user:private-password@redis.example.org?secret=token",
            )
        message = str(raised.exception)
        self.assertNotIn("private-password", message)
        self.assertNotIn("secret=token", message)

    def test_development_does_not_require_redis(self):
        configured = Settings(app_env="development")
        self.assertIsNone(configured.rate_limit_redis_url)

    def test_production_accepts_valid_tls_redis_url(self):
        configured = Settings(
            app_env="production",
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
            admin_email="admin@example.org",
            admin_password="Long-enough-admin-password!",
            client_url="https://attendance.example.org",
            rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
        )
        self.assertTrue(configured.rate_limit_redis_url.startswith("rediss://"))


class RateLimitLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_production_uses_mongodb_when_redis_is_not_configured(self):
        collection = AtomicFakeMongoCollection()
        limiter = SharedRateLimiter(
            environment="production",
            redis_url=None,
            key_secret="production-key-secret",
            mongo_collection=collection,
        )

        await limiter.connect()
        self.assertIsInstance(limiter._store, MongoRateLimitStore)
        self.assertEqual(collection.indexes[0][0], "expires_at")
        self.assertEqual(
            await limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000),
            (True, 0),
        )
        self.assertFalse(
            (await limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000))[0]
        )

    async def test_mongodb_sliding_window_is_shared_and_atomic(self):
        from app.middleware import rate_limit

        collection = AtomicFakeMongoCollection()
        limiters = [
            SharedRateLimiter(
                environment="production",
                redis_url=None,
                key_secret="production-key-secret",
                mongo_collection=collection,
            )
            for _ in range(2)
        ]
        for limiter in limiters:
            await limiter.connect()

        previous = rate_limit.settings.rate_limit_login
        rate_limit.settings.rate_limit_login = "5/minute"
        middlewares = [
            SensitiveRateLimitMiddleware(None, limiter=limiter)
            for limiter in limiters
        ]
        try:
            responses = await asyncio.gather(*[
                self.dispatch_for(middlewares[index % 2])
                for index in range(20)
            ])
        finally:
            rate_limit.settings.rate_limit_login = previous

        self.assertEqual(sum(response.status_code == 200 for response in responses), 5)
        self.assertEqual(sum(response.status_code == 429 for response in responses), 15)

    async def test_mongodb_storage_failure_fails_closed(self):
        collection = AtomicFakeMongoCollection()
        limiter = SharedRateLimiter(
            environment="production",
            redis_url=None,
            key_secret="production-key-secret",
            mongo_collection=collection,
        )
        await limiter.connect()
        collection.fail = True
        middleware = SensitiveRateLimitMiddleware(None, limiter=limiter)

        response = await self.dispatch_for(middleware)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.body, b'{"detail":"Rate limiting service unavailable"}')

    async def test_mongodb_expired_window_allows_a_new_request(self):
        collection = AtomicFakeMongoCollection()
        limiter = SharedRateLimiter(
            environment="production",
            redis_url=None,
            key_secret="production-key-secret",
            mongo_collection=collection,
        )
        await limiter.connect()

        first = await limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000)
        blocked = await limiter.check("127.0.0.1", "/api/auth/login", 1, 60_000)
        collection.now += timedelta(milliseconds=60_000)
        after_expiration = await limiter.check(
            "127.0.0.1",
            "/api/auth/login",
            1,
            60_000,
        )

        self.assertEqual(first, (True, 0))
        self.assertFalse(blocked[0])
        self.assertEqual(after_expiration, (True, 0))

    async def dispatch_for(self, middleware):
        async def next_response(_request):
            return SimpleNamespace(status_code=200)

        request = SimpleNamespace(
            url=SimpleNamespace(path="/api/auth/login"),
            client=SimpleNamespace(host="127.0.0.1"),
        )
        return await middleware.dispatch(request, next_response)

    async def test_redis_connects_and_closes_through_async_client_lifecycle(self):
        client = SimpleNamespace(
            ping=AsyncMock(return_value=True),
            eval=AsyncMock(return_value=[1, 0]),
            aclose=AsyncMock(),
        )
        limiter = SharedRateLimiter(
            environment="production",
            redis_url="rediss://user:password@redis.example.org:6380/0",
            key_secret="production-key-secret",
        )
        with patch("redis.asyncio.Redis.from_url", return_value=client) as from_url:
            await limiter.connect()
            from_url.assert_called_once()
            self.assertEqual(await limiter.check("127.0.0.1", "/api/auth/login", 1, 1000), (True, 0))
            await limiter.close()

        client.ping.assert_awaited_once()
        client.aclose.assert_awaited_once()

    async def test_failed_startup_ping_closes_client_and_does_not_expose_url(self):
        redis_url = "rediss://private-user:private-password@redis.example.org:6380/0"
        client = SimpleNamespace(ping=AsyncMock(side_effect=ConnectionError(redis_url)), aclose=AsyncMock())
        limiter = SharedRateLimiter(
            environment="production",
            redis_url=redis_url,
            key_secret="production-key-secret",
        )
        with patch("redis.asyncio.Redis.from_url", return_value=client):
            with self.assertRaises(RuntimeError) as raised:
                await limiter.connect()

        client.aclose.assert_awaited_once()
        self.assertNotIn("private-password", str(raised.exception))
        self.assertIsNone(limiter._store)


if __name__ == "__main__":
    unittest.main()
