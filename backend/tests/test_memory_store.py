import asyncio
import unittest

from app.core.database import RAMStorageManager
from app.core.errors import DuplicateKeyError
from app.core.memory_store import MemoryDatabase


class MemoryStoreTests(unittest.TestCase):
    def test_unique_indexes_and_nested_inclusion_projection(self):
        async def exercise():
            users = MemoryDatabase()["users"]
            await users.create_index("email", unique=True)
            await users.insert_one({
                "email": "staff@example.org",
                "profile": {"name": "Staff", "department": "Science"},
            })

            projected = await users.find_one(
                {"email": "staff@example.org"},
                {"profile.name": 1, "_id": 0},
            )
            self.assertEqual(projected, {"profile": {"name": "Staff"}})
            with self.assertRaises(DuplicateKeyError):
                await users.insert_one({"email": "staff@example.org"})

        asyncio.run(exercise())

    def test_upsert_applies_set_on_insert_only_once(self):
        async def exercise():
            records = MemoryDatabase()["records"]
            first = await records.update_one(
                {"owner_id": "owner-1", "key": "session-1"},
                {"$set": {"count": 1}, "$setOnInsert": {"created_at": "first"}},
                upsert=True,
            )
            second = await records.update_one(
                {"owner_id": "owner-1", "key": "session-1"},
                {"$set": {"count": 2}, "$setOnInsert": {"created_at": "second"}},
                upsert=True,
            )
            stored = await records.find_one({"owner_id": "owner-1", "key": "session-1"})

            self.assertIsNotNone(first.upserted_id)
            self.assertIsNone(second.upserted_id)
            self.assertEqual(stored["count"], 2)
            self.assertEqual(stored["created_at"], "first")

        asyncio.run(exercise())

    def test_closing_storage_clears_all_process_local_data(self):
        async def exercise():
            manager = RAMStorageManager()
            await manager.connect()
            await manager.database["records"].insert_one({"id": "volatile"})
            self.assertTrue(await manager.ping())

            await manager.close()
            self.assertFalse(await manager.ping())
            with self.assertRaises(RuntimeError):
                _ = manager.database

            await manager.connect()
            self.assertIsNone(await manager.database["records"].find_one({"id": "volatile"}))
            await manager.close()

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
