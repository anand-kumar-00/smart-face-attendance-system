"""Server-side administrator bootstrap and recovery commands."""

import argparse
import asyncio
import getpass
import logging
import os
from datetime import datetime, timezone
from secrets import token_hex

import bcrypt
from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError

from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def read_password(confirm: bool = False) -> str:
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < 10:
        raise SystemExit("Password must contain at least 10 characters")
    if confirm:
        if input("Type RESET to confirm password reset: ") != "RESET":
            raise SystemExit("Reset cancelled")
    return password


async def run(command: str, email: str | None, name: str | None) -> None:
    client = AsyncMongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_timeout_ms)
    try:
        db = client[settings.mongodb_db_name]
        users = db["users"]
        if command == "add-admin":
            normalized_email = email.strip().lower()
            existing = await users.find_one({"email": normalized_email})
            if existing:
                if existing.get("role") == "admin":
                    print("Administrator already exists; no changes made.")
                    return
                raise SystemExit("That email already belongs to a non-administrator account")
            password = read_password()
            record = {"id": token_hex(16), "name": name.strip(), "email": normalized_email,
                      "role": "admin", "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
                      "token_version": 0, "created_at": datetime.now(timezone.utc)}
            try:
                await users.insert_one(record)
            except DuplicateKeyError as error:
                raise SystemExit("That email is already in use") from error
            print(f"Administrator created: {normalized_email}")
        elif command == "create-admin":
            if await users.find_one({"role": "admin"}, {"_id": 1}):
                print("An administrator already exists; no changes made.")
                return
            locks = db["system_locks"]
            try:
                await locks.insert_one({"_id": "administrator-bootstrap"})
            except DuplicateKeyError:
                print("Administrator bootstrap is already in progress or completed; no changes made.")
                return
            try:
                if await users.find_one({"role": "admin"}, {"_id": 1}):
                    print("An administrator already exists; no changes made.")
                else:
                    if await users.find_one({"email": email.lower()}, {"_id": 1}):
                        raise SystemExit("That email is already in use")
                    password = read_password()
                    record = {"id": token_hex(16), "name": name.strip(), "email": email.strip().lower(),
                              "role": "admin", "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
                              "token_version": 0, "created_at": datetime.now(timezone.utc)}
                    await users.insert_one(record)
            except BaseException:
                await locks.delete_one({"_id": "administrator-bootstrap"})
                raise
            if "record" in locals():
                print(f"Administrator created: {record['email']}")
                await locks.delete_one({"_id": "administrator-bootstrap"})
            else:
                await locks.delete_one({"_id": "administrator-bootstrap"})
        else:
            admin = await users.find_one({"role": "admin", "email": email.strip().lower()})
            if not admin:
                raise SystemExit("Administrator account not found")
            password = read_password(confirm=True)
            await users.update_one({"_id": admin["_id"]}, {"$set": {
                "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
                "token_version": admin.get("token_version", 0) + 1,
                "password_reset_at": datetime.now(timezone.utc),
            }})
            await db["security_events"].insert_one({"event": "admin_password_reset", "user_id": admin["id"],
                "email": admin["email"], "at": datetime.now(timezone.utc), "actor": "server-cli"})
            logging.warning("Admin password reset for %s; active sessions invalidated", admin["email"])
            print("Administrator password reset; existing sessions are invalidated.")
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-admin")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True)
    add = commands.add_parser("add-admin")
    add.add_argument("--email", required=True)
    add.add_argument("--name", required=True)
    reset = commands.add_parser("reset-admin-password")
    reset.add_argument("--email", required=True)
    args = parser.parse_args()
    asyncio.run(run(args.command, args.email, getattr(args, "name", None)))


if __name__ == "__main__":
    main()
