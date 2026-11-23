"""MongoDB connection management using PyMongo's native async API."""

import logging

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
        self._client = AsyncMongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=settings.mongodb_timeout_ms,
        )
        self._database = self._client[settings.mongodb_db_name]

        if await self.ping():
            logger.info("Connected to MongoDB database '%s'", settings.mongodb_db_name)
        else:
            logger.warning("MongoDB is not reachable. Check MONGODB_URI in backend/.env")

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
