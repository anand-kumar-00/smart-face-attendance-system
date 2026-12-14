"""Server-side classroom geofence and one-time verification proof helpers."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import asin, cos, radians, sin, sqrt
from secrets import token_urlsafe

from fastapi import HTTPException
from pymongo import ReturnDocument

PROOF_TTL = timedelta(minutes=3)
GPS_FRESHNESS = timedelta(seconds=60)
EARTH_RADIUS_METERS = 6_371_000


def haversine_meters(latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float) -> float:
    lat1, lat2 = radians(latitude_a), radians(latitude_b)
    delta_lat = lat2 - lat1
    delta_lon = radians(longitude_b - longitude_a)
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * asin(min(1.0, sqrt(value)))


def _proof_hash(proof: str) -> str:
    return sha256(proof.encode("utf-8")).hexdigest()


async def resolve_staff_class(database, user: dict, class_id: str, session=None) -> tuple[dict, dict]:
    class_item = await database["classes"].find_one(
        {"owner_id": user["id"], "id": class_id}, session=session
    )
    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found")
    location_id = class_item.get("location_id")
    if not location_id:
        raise HTTPException(status_code=403, detail="Classroom location is not assigned")
    location = await database["classroom_locations"].find_one(
        {"id": location_id, "active": True}, session=session
    )
    if location is None:
        raise HTTPException(status_code=403, detail="Assigned classroom is unavailable")
    return class_item, location


async def issue_location_proof(database, user: dict, request, session=None) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    timestamp = request.timestamp
    if timestamp.tzinfo is None:
        raise HTTPException(status_code=422, detail="Location timestamp must include a timezone")
    age = abs((now - timestamp.astimezone(timezone.utc)).total_seconds())
    if age > GPS_FRESHNESS.total_seconds():
        raise HTTPException(status_code=403, detail="Location is stale")
    class_item, location = await resolve_staff_class(database, user, request.class_id, session)
    if request.accuracy_meters > location["max_accuracy_meters"]:
        raise HTTPException(status_code=403, detail="Location accuracy is too low")
    distance = haversine_meters(
        request.latitude, request.longitude,
        location["latitude"], location["longitude"],
    )
    if distance > location["radius_meters"]:
        raise HTTPException(status_code=403, detail="Outside the assigned classroom")

    proof = token_urlsafe(32)
    expires_at = now + PROOF_TTL
    await database["location_verifications"].insert_one({
        "proof_hash": _proof_hash(proof),
        "user_id": user["id"],
        "class_id": class_item["id"],
        "location_id": location["id"],
        "class_location_version": class_item.get("location_revision", 0),
        "location_revision": location.get("revision", 0),
        "issued_at": now,
        "expires_at": expires_at,
        "used": False,
        "accuracy_band": "high" if request.accuracy_meters <= 25 else "acceptable",
    }, session=session)
    return proof, expires_at


async def validate_location_proof(database, user: dict, class_id: str, proof: str, *, consume: bool = False, session=None) -> dict:
    if not proof or len(proof) > 200:
        raise HTTPException(status_code=403, detail="Fresh classroom verification required")
    class_item, location = await resolve_staff_class(database, user, class_id, session)
    query = {
        "proof_hash": _proof_hash(proof),
        "user_id": user["id"],
        "class_id": class_id,
        "location_id": location["id"],
        "expires_at": {"$gt": datetime.now(timezone.utc)},
        "used": False,
    }
    if consume:
        proof_record = await database["location_verifications"].find_one_and_update(
            query, {"$set": {"used": True, "used_at": datetime.now(timezone.utc)}},
            return_document=ReturnDocument.AFTER, session=session,
        )
    else:
        proof_record = await database["location_verifications"].find_one(query, session=session)
    if proof_record is None:
        raise HTTPException(status_code=403, detail="Classroom verification expired or already used")
    if (
        proof_record.get("location_revision", 0) != location.get("revision", 0)
        or proof_record.get("class_location_version", 0) != class_item.get("location_revision", 0)
    ):
        raise HTTPException(status_code=403, detail="Classroom assignment changed; verify again")
    return proof_record


async def validate_active_attendance_session(
    database, user: dict, class_id: str, active_session_id: str, session=None,
) -> dict:
    now = datetime.now(timezone.utc)
    active = await database["active_attendance_sessions"].find_one({
        "id": active_session_id,
        "owner_id": user["id"],
        "user_id": user["id"],
        "class_id": class_id,
        "status": "active",
        "expires_at": {"$gt": now},
        "location_proof_expires_at": {"$gt": now},
    }, session=session)
    if active is None:
        raise HTTPException(status_code=403, detail="Active classroom session verification required")
    class_item, location = await resolve_staff_class(database, user, class_id, session)
    if (
        active.get("location_id") != location["id"]
        or active.get("location_revision", 0) != location.get("revision", 0)
        or active.get("class_location_version", 0) != class_item.get("location_revision", 0)
    ):
        raise HTTPException(status_code=403, detail="Classroom assignment changed; start verification again")
    return active
