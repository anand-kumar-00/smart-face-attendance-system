import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import bcrypt

import app.main as main_module


class AdminBootstrapTests(unittest.TestCase):
    def test_configured_admin_is_hashed_and_bootstrapped_idempotently(self):
        async def exercise():
            stored = {}

            class Users:
                async def find_one(self, query):
                    return stored.get(query["email"])

                async def insert_one(self, document):
                    stored[document["email"]] = document

            users = Users()
            database = {"users": users}
            settings = SimpleNamespace(
                admin_email=" Admin@Example.org ",
                admin_name="Local Administrator",
                admin_password="Long-enough-admin-password!",
            )
            mongo = SimpleNamespace(database=database)
            with patch.object(main_module, "settings", settings), patch.object(main_module, "mongo", mongo):
                await main_module._bootstrap_configured_admin()
                await main_module._bootstrap_configured_admin()

            self.assertEqual(len(stored), 1)
            record = stored["admin@example.org"]
            self.assertEqual(record["email"], "admin@example.org")
            self.assertEqual(record["name"], "Local Administrator")
            self.assertEqual(record["role"], "admin")
            self.assertTrue(bcrypt.checkpw(
                settings.admin_password.encode("utf-8"),
                record["password_hash"].encode("ascii"),
            ))

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
