"""List and optionally delete MongoDB face templates older than the retention period."""

import argparse
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from pymongo import AsyncMongoClient  # noqa: E402


async def cleanup(apply: bool) -> None:
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI must be configured")
    if settings.face_retention_days < 1:
        raise RuntimeError("FACE_RETENTION_DAYS must be at least 1")

    client = AsyncMongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    try:
        await client.admin.command("ping")
        database = client[settings.mongodb_database]
        cutoff = datetime.now(timezone.utc) - timedelta(days=settings.face_retention_days)
        expired = await database["face_templates"].find(
            {"created_at": {"$lt": cutoff}},
            {"student_id": 1, "owner_id": 1, "created_at": 1},
        ).to_list(length=None)
        print(
            f"{'Deleting' if apply else 'Dry run'}: {len(expired)} template(s) "
            f"older than {settings.face_retention_days} days"
        )
        if not apply:
            return

        for template in expired:
            student_id = template.get("student_id")
            owner_id = template.get("owner_id")
            created_at = template.get("created_at")
            if not isinstance(student_id, str) or not isinstance(owner_id, str):
                raise RuntimeError("MongoDB contains a face template with invalid ownership fields")
            async with client.start_session() as session:
                async with await session.start_transaction():
                    deleted = await database["face_templates"].delete_one(
                        {
                            "_id": student_id,
                            "owner_id": owner_id,
                            "created_at": created_at,
                        },
                        session=session,
                    )
                    if deleted.deleted_count:
                        await database["students"].update_one(
                            {"id": student_id, "owner_id": owner_id},
                            {"$set": {"faceRegistered": False}, "$unset": {
                                "faceConsentAt": "",
                                "faceConsentVersion": "",
                            }},
                            session=session,
                        )
    finally:
        await client.close()


parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true", help="Delete listed templates; default is dry run")
arguments = parser.parse_args()
asyncio.run(cleanup(arguments.apply))
