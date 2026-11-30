"""MongoDB connection management using PyMongo's native async API."""

import logging
import asyncio

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import settings

logger = logging.getLogger(__name__)


class MongoManager:
    """Owns the single MongoDB client shared by the whole application."""

    def __init__(self) -> None:
        self._client: AsyncMongoClient | None = None
        self._database: AsyncDatabase | None = None

    async def connect(self) -> None:
        last_error = None
        for attempt in range(3):
            if self._client is not None:
                await self._client.close()
            self._client = AsyncMongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=settings.mongodb_timeout_ms,
                connectTimeoutMS=settings.mongodb_timeout_ms,
                retryReads=True,
                retryWrites=True,
            )
            self._database = self._client[settings.mongodb_db_name]
            if await self.ping():
                logger.info("Connected to MongoDB database '%s'", settings.mongodb_db_name)
                return
            last_error = RuntimeError("MongoDB is not reachable")
            if attempt < 2:
                await asyncio.sleep(1 * (attempt + 1))
        logger.warning("MongoDB is not reachable after retries. Check MONGODB_URI")
        if settings.app_env == "production":
            raise RuntimeError("Could not connect to MongoDB") from last_error

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
            self._database = None
            logger.info("MongoDB connection closed")

    async def ping(self) -> bool:
        if self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
            return True
        except PyMongoError as error:
            logger.warning("MongoDB ping failed: %s", error)
            return False

    @property
    def database(self) -> AsyncDatabase:
        if self._database is None:
            raise RuntimeError("Database is not initialised. Call connect() first.")
        return self._database


mongo = MongoManager()
