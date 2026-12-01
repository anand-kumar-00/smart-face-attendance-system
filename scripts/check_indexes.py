"""Verify the required application indexes against the configured MongoDB."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from pymongo import AsyncMongoClient

from app.core.config import settings

EXPECTED = {
    "users": {"email_1"},
    "students": {"owner_id_1_id_1", "owner_id_1_studentCode_1", "owner_id_1_email_1"},
    "classes": {"owner_id_1_id_1"},
    "sessions": {"owner_id_1_id_1", "owner_id_1_scheduleKey_1"},
}


async def main():
    client = AsyncMongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_timeout_ms)
    try:
        db = client[settings.mongodb_db_name]
        failed = False
        for collection, required in EXPECTED.items():
            cursor = await db[collection].list_indexes()
            names = {item["name"] async for item in cursor}
            missing = required - names
            print(f"{'PASS' if not missing else 'FAIL'} {collection}: {', '.join(sorted(missing)) or 'indexes present'}")
            failed |= bool(missing)
        if failed:
            raise SystemExit(1)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
