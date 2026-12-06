"""MongoDB Atlas database connection and lifecycle management."""

import logging

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app.core.config import settings

logger = logging.getLogger(__name__)


class MongoDBManager:
    """Owns the asynchronous MongoDB client and selected database."""

    def __init__(self, uri: str | None = None, database_name: str | None = None) -> None:
        self._uri = uri if uri is not None else settings.mongodb_uri
        self._database_name = (
            database_name if database_name is not None else settings.mongodb_database
        )
        self._client: AsyncMongoClient | None = None
        self._database = None

    async def connect(self) -> None:
        uri = (self._uri or "").strip()
        if not uri:
            raise RuntimeError("MONGODB_URI is not configured")
        if not self._database_name.strip():
            raise RuntimeError("MONGODB_DATABASE cannot be empty")
        if self._client is not None:
            return

        client: AsyncMongoClient | None = None
        try:
            client = AsyncMongoClient(
                uri,
                serverSelectionTimeoutMS=5000,
            )
            await client.admin.command("ping")
            database = client[self._database_name]
            self._client = client
            self._database = database
            logger.info("Connected to MongoDB database %s", self._database_name)
        except BaseException:
            if client is not None:
                try:
                    await client.close()
                except Exception:
                    # Keep the connection failure as the startup error; do not
                    # log driver details that could contain connection secrets.
                    logger.error("Unable to close failed MongoDB client")
            self._client = None
            self._database = None
            logger.error("Unable to connect to MongoDB")
            raise

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
        self._client = None
        self._database = None
        logger.info("MongoDB client closed")

    async def ping(self) -> bool:
        if self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    @property
    def database(self):
        if self._database is None:
            raise RuntimeError("MongoDB is not initialised. Call connect() first.")
        return self._database

    @property
    def client(self) -> AsyncMongoClient:
        if self._client is None:
            raise RuntimeError("MongoDB is not initialised. Call connect() first.")
        return self._client


mongo = MongoDBManager()
