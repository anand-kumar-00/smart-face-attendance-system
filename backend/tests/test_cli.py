import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import cli
from app.api.auth import create_access_token, get_current_user


class Collection:
    def __init__(self, existing=None):
        self.existing = existing
        self.insert_one = AsyncMock()
        self.update_one = AsyncMock()
        self.delete_one = AsyncMock()

    async def find_one(self, query, projection=None):
        if query.get("role") == "admin":
            return self.existing
        if query.get("email") and self.existing and self.existing.get("email") == query["email"]:
            return self.existing
        return None


class Database:
    def __init__(self, admin=None):
        self.users = Collection(admin)
        self.security_events = Collection()
        self.system_locks = Collection()

    def __getitem__(self, name):
        return getattr(self, name)


class Client:
    def __init__(self, database):
        self.database = database
        self.close = AsyncMock()

    def __getitem__(self, name):
        return self.database


class AdminCliTests(unittest.TestCase):
    def test_create_admin_inserts_only_when_absent(self):
        db = Database()
        client = Client(db)
        with patch.object(cli, "AsyncMongoClient", return_value=client), \
             patch.dict(os.environ, {"ADMIN_PASSWORD": "long-enough-test-password"}), \
             patch("builtins.print"):
            asyncio.run(cli.run("create-admin", "admin@example.org", "Admin"))
            self.assertEqual(db.users.insert_one.await_count, 1)

    def test_add_admin_can_provision_an_additional_admin_idempotently(self):
        db = Database({"role": "admin", "email": "existing@example.org"})
        client = Client(db)
        with patch.object(cli, "AsyncMongoClient", return_value=client), \
             patch.dict(os.environ, {"ADMIN_PASSWORD": "Temporary-Test-Password!"}), \
             patch("builtins.print"):
            asyncio.run(cli.run("add-admin", "itsanandbhagat47@gmail.com", "Anand"))
            created = db.users.insert_one.await_args.args[0]
            self.assertEqual(created["role"], "admin")
            self.assertEqual(created["email"], "itsanandbhagat47@gmail.com")
            self.assertNotEqual(created["password_hash"], "Temporary-Test-Password!")
            db.users.existing = created
            asyncio.run(cli.run("add-admin", "itsanandbhagat47@gmail.com", "Anand"))
            self.assertEqual(db.users.insert_one.await_count, 1)
            db.users.existing = {"role": "admin"}
            asyncio.run(cli.run("create-admin", "admin@example.org", "Admin"))
            self.assertEqual(db.users.insert_one.await_count, 1)

    def test_password_reset_updates_version_and_logs_event_after_confirmation(self):
        db = Database({"_id": "mongo-id", "id": "u1", "email": "admin@example.org", "token_version": 2})
        client = Client(db)
        with patch.object(cli, "AsyncMongoClient", return_value=client), \
             patch.dict(os.environ, {"ADMIN_PASSWORD": "long-enough-test-password"}), \
             patch("builtins.input", return_value="RESET"), patch("builtins.print"):
            asyncio.run(cli.run("reset-admin-password", "admin@example.org", None))
        update = db.users.update_one.await_args.args[1]["$set"]
        self.assertEqual(update["token_version"], 3)
        self.assertEqual(db.security_events.insert_one.await_count, 1)

    def test_incremented_token_version_invalidates_existing_session(self):
        user = {"id": "u1", "role": "admin", "name": "Admin", "email": "admin@example.org", "token_version": 3}
        users = type("Users", (), {"find_one": AsyncMock(return_value=user)})()
        fake_mongo = type("Mongo", (), {"database": {"users": users}})()
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=create_access_token("u1", "admin", token_version=2)
        )
        with patch("app.api.auth.mongo", fake_mongo):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(get_current_user(credentials))
        self.assertEqual(error.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
