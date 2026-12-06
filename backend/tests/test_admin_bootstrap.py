import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import bcrypt

from app.core.memory_store import MemoryDatabase
import app.main as main_module


class AdminBootstrapTests(unittest.TestCase):
    def test_configured_admin_is_hashed_and_bootstrapped_idempotently(self):
        async def exercise():
            database = MemoryDatabase()
            settings = SimpleNamespace(
                admin_email=" Admin@Example.org ",
                admin_name="Local Administrator",
                admin_password="Long-enough-admin-password!",
            )
            mongo = SimpleNamespace(database=database)
            with patch.object(main_module, "settings", settings), patch.object(main_module, "mongo", mongo):
                await main_module._bootstrap_configured_admin()
                await main_module._bootstrap_configured_admin()

            users = await database["users"].find().to_list()
            self.assertEqual(len(users), 1)
            self.assertEqual(users[0]["email"], "admin@example.org")
            self.assertEqual(users[0]["name"], "Local Administrator")
            self.assertEqual(users[0]["role"], "admin")
            self.assertTrue(bcrypt.checkpw(
                settings.admin_password.encode("utf-8"),
                users[0]["password_hash"].encode("ascii"),
            ))

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
