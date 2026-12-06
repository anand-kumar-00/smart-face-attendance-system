"""Process-local RAM storage used by the backend."""

import logging

from app.core.memory_store import MemoryDatabase

logger = logging.getLogger(__name__)


class RAMStorageManager:
    """Owns the in-memory document store shared by the application process."""

    def __init__(self) -> None:
        self._database: MemoryDatabase | None = None

    async def connect(self) -> None:
        if self._database is None:
            self._database = MemoryDatabase()
            logger.info("Started process-local RAM storage")

    async def close(self) -> None:
        if self._database is not None:
            self._database = None
            logger.info("Process-local RAM storage cleared")

    async def ping(self) -> bool:
        return self._database is not None

    @property
    def database(self) -> MemoryDatabase:
        if self._database is None:
            raise RuntimeError("RAM storage is not initialised. Call connect() first.")
        return self._database


mongo = RAMStorageManager()
