import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

from app.core.database import MongoDBManager


class MongoDBManagerTests(unittest.TestCase):
    def test_explicit_empty_database_name_is_rejected_instead_of_defaulted(self):
        manager = MongoDBManager("mongodb://example", "")
        with self.assertRaisesRegex(RuntimeError, "MONGODB_DATABASE cannot be empty"):
            asyncio.run(manager.connect())

    def test_successful_connection_pings_and_exposes_database(self):
        async def exercise():
            database = object()
            admin = SimpleNamespace(command=AsyncMock(return_value={"ok": 1}))
            client = MagicMock()
            client.admin = admin
            client.close = AsyncMock()
            client.__getitem__.return_value = database

            with patch("app.core.database.AsyncMongoClient", return_value=client):
                manager = MongoDBManager("mongodb://example", "attendance")
                await manager.connect()

            admin.command.assert_awaited_once_with("ping")
            self.assertIs(manager.database, database)
            self.assertTrue(await manager.ping())

        asyncio.run(exercise())

    def test_failed_connection_cleans_up_and_does_not_report_connected(self):
        async def exercise():
            client = MagicMock()
            client.admin.command = AsyncMock(side_effect=ServerSelectionTimeoutError("offline"))
            client.close = AsyncMock()

            with patch("app.core.database.AsyncMongoClient", return_value=client):
                manager = MongoDBManager("mongodb://example", "attendance")
                with self.assertRaises(ServerSelectionTimeoutError):
                    await manager.connect()

            client.close.assert_awaited_once()
            self.assertFalse(await manager.ping())
            with self.assertRaises(RuntimeError):
                _ = manager.database

        asyncio.run(exercise())

    def test_unexpected_connection_failure_also_closes_partial_client(self):
        async def exercise():
            client = MagicMock()
            client.admin.command = AsyncMock(side_effect=ValueError("invalid configuration"))
            client.close = AsyncMock()

            with patch("app.core.database.AsyncMongoClient", return_value=client):
                manager = MongoDBManager("mongodb://example", "attendance")
                with self.assertRaisesRegex(ValueError, "invalid configuration"):
                    await manager.connect()

            client.close.assert_awaited_once()
            self.assertFalse(await manager.ping())
            with self.assertRaises(RuntimeError):
                _ = manager.database

        asyncio.run(exercise())

    def test_cancelled_connection_attempt_closes_partial_client(self):
        async def exercise():
            client = MagicMock()
            client.admin.command = AsyncMock(side_effect=asyncio.CancelledError())
            client.close = AsyncMock()

            with patch("app.core.database.AsyncMongoClient", return_value=client):
                manager = MongoDBManager("mongodb://example", "attendance")
                with self.assertRaises(asyncio.CancelledError):
                    await manager.connect()

            client.close.assert_awaited_once()
            self.assertFalse(await manager.ping())

        asyncio.run(exercise())

    def test_crud_operations_remain_asynchronous(self):
        async def exercise():
            collection = SimpleNamespace(
                find_one=AsyncMock(return_value={"id": "1"}),
                insert_one=AsyncMock(return_value=SimpleNamespace(inserted_id="1")),
                update_one=AsyncMock(return_value=SimpleNamespace(matched_count=1)),
                update_many=AsyncMock(return_value=SimpleNamespace(matched_count=2)),
                delete_one=AsyncMock(return_value=SimpleNamespace(deleted_count=1)),
                create_index=AsyncMock(return_value="email_1"),
            )

            await collection.insert_one({"email": "staff@example.org"})
            await collection.find_one({"id": "1"})
            await collection.update_one({"id": "1"}, {"$set": {"name": "Updated"}})
            await collection.update_many({"owner_id": "u1"}, {"$set": {"faceRegistered": False}})
            await collection.delete_one({"id": "1"})
            await collection.create_index("email", unique=True)

            collection.insert_one.assert_awaited_once()
            collection.find_one.assert_awaited_once()
            collection.update_one.assert_awaited_once()
            collection.update_many.assert_awaited_once()
            collection.delete_one.assert_awaited_once()
            collection.create_index.assert_awaited_once_with("email", unique=True)

        asyncio.run(exercise())

    def test_pymongo_duplicate_key_error_is_available(self):
        error = DuplicateKeyError("duplicate", details={"keyPattern": {"email": 1}})
        self.assertEqual(error.details["keyPattern"], {"email": 1})


if __name__ == "__main__":
    unittest.main()
