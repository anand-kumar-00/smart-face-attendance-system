"""Administrator location management and staff geofence verification."""

from datetime import datetime, timedelta, timezone
from secrets import token_hex

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.auth import require_admin, require_staff
from app.core.database import mongo
from app.schemas.locations import (
    ClassAssignmentRequest,
    ActiveSessionResponse,
    ActiveSessionStartRequest,
    LocationAuditResponse,
    LocationCreate,
    LocationResponse,
    LocationUpdate,
    LocationVerificationRequest,
    LocationVerificationResponse,
)
from app.services.geofence import issue_location_proof, resolve_staff_class, validate_location_proof

admin_router = APIRouter(prefix="/admin", tags=["Administrator locations"])
attendance_router = APIRouter(prefix="/attendance", tags=["Classroom verification"])


def _response(document: dict) -> LocationResponse:
    return LocationResponse(**{key: value for key, value in document.items() if key != "_id"})


async def ensure_location_indexes() -> None:
    db = mongo.database
    await db["classroom_locations"].create_index("id", unique=True, name="classroom_locations_id")
    await db["classroom_locations"].create_index("active", name="classroom_locations_active")
    await db["location_audit"].create_index([("location_id", 1), ("timestamp", -1)])
    await db["location_verifications"].create_index("proof_hash", unique=True)
    await db["location_verifications"].create_index("expires_at", expireAfterSeconds=0)
    await db["location_verifications"].create_index([("user_id", 1), ("class_id", 1), ("expires_at", 1)])
    await db["active_attendance_sessions"].create_index("id", unique=True, name="active_attendance_session_id")
    await db["active_attendance_sessions"].create_index("expires_at", expireAfterSeconds=0)
    await db["active_attendance_sessions"].create_index([("owner_id", 1), ("class_id", 1), ("status", 1)])


async def _audit(actor: dict, action: str, location_id: str, fields: list[str], session=None) -> None:
    await mongo.database["location_audit"].insert_one({
        "id": token_hex(16),
        "actor_id": actor["id"],
        "action": action,
        "location_id": location_id,
        "changed_fields": sorted(set(fields)),
        "timestamp": datetime.now(timezone.utc),
    }, session=session)


@admin_router.post("/locations", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(body: LocationCreate, admin: dict = Depends(require_admin)) -> LocationResponse:
    now = datetime.now(timezone.utc)
    document = {
        "id": f"loc_{token_hex(12)}", **body.model_dump(),
        "created_by": admin["id"], "created_at": now, "updated_at": now, "revision": 1,
    }
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            await mongo.database["classroom_locations"].insert_one(document, session=db_session)
            await _audit(admin, "create", document["id"], list(body.model_fields_set), db_session)
    return _response(document)


@admin_router.get("/locations", response_model=list[LocationResponse])
async def list_locations(admin: dict = Depends(require_admin)) -> list[LocationResponse]:
    docs = await mongo.database["classroom_locations"].find({}).sort("name", 1).to_list(length=None)
    for doc in docs:
        await _audit(admin, "view", doc["id"], ["latitude", "longitude", "radius_meters", "max_accuracy_meters"])
    return [_response(doc) for doc in docs]


@admin_router.get("/locations/{location_id}", response_model=LocationResponse)
async def get_location(location_id: str, admin: dict = Depends(require_admin)) -> LocationResponse:
    doc = await mongo.database["classroom_locations"].find_one({"id": location_id})
    if doc is None:
        raise HTTPException(status_code=404, detail="Classroom location not found")
    await _audit(admin, "view", location_id, ["latitude", "longitude", "radius_meters", "max_accuracy_meters"])
    return _response(doc)


@admin_router.put("/locations/{location_id}", response_model=LocationResponse)
async def update_location(location_id: str, body: LocationUpdate, admin: dict = Depends(require_admin)) -> LocationResponse:
    collection = mongo.database["classroom_locations"]
    changes = body.model_dump()
    changes["updated_at"] = datetime.now(timezone.utc)
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            existing = await collection.find_one({"id": location_id}, session=db_session)
            if existing is None:
                raise HTTPException(status_code=404, detail="Classroom location not found")
            await collection.update_one(
                {"id": location_id}, {"$set": changes, "$inc": {"revision": 1}}, session=db_session
            )
            await _audit(admin, "update", location_id, list(body.model_fields_set), db_session)
            updated = await collection.find_one({"id": location_id}, session=db_session)
    return _response(updated)


@admin_router.patch("/locations/{location_id}/active", response_model=LocationResponse)
async def set_location_active(location_id: str, active: bool, admin: dict = Depends(require_admin)) -> LocationResponse:
    collection = mongo.database["classroom_locations"]
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            result = await collection.update_one(
                {"id": location_id},
                {
                    "$set": {"active": active, "updated_at": datetime.now(timezone.utc)},
                    "$inc": {"revision": 1},
                },
                session=db_session,
            )
            if not result.matched_count:
                raise HTTPException(status_code=404, detail="Classroom location not found")
            await _audit(admin, "activate" if active else "deactivate", location_id, ["active"], db_session)
            updated = await collection.find_one({"id": location_id}, session=db_session)
    return _response(updated)


@admin_router.delete("/locations/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(location_id: str, admin: dict = Depends(require_admin)) -> None:
    db = mongo.database
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            location = await db["classroom_locations"].find_one({"id": location_id}, session=db_session)
            if location is None:
                raise HTTPException(status_code=404, detail="Classroom location not found")
            if (
                await db["classes"].find_one({"location_id": location_id}, session=db_session)
                or await db["sessions"].find_one({"location_id": location_id}, session=db_session)
            ):
                raise HTTPException(status_code=409, detail="Location is referenced by a class or attendance history; deactivate it instead")
            await _audit(admin, "delete", location_id, [], db_session)
            await db["classroom_locations"].delete_one({"id": location_id}, session=db_session)


@admin_router.get("/locations/{location_id}/audit", response_model=list[LocationAuditResponse])
async def location_audit(location_id: str, admin: dict = Depends(require_admin)) -> list[LocationAuditResponse]:
    await _audit(admin, "view_audit", location_id, ["audit_history"])
    docs = await mongo.database["location_audit"].find({"location_id": location_id}).sort("timestamp", -1).to_list(length=500)
    if not docs:
        raise HTTPException(status_code=404, detail="Location audit history not found")
    return [LocationAuditResponse(**{k: v for k, v in doc.items() if k != "_id"}) for doc in docs]


@admin_router.get("/classes")
async def list_assignable_classes(_: dict = Depends(require_admin)) -> list[dict]:
    classes = await mongo.database["classes"].find({}, {"id": 1, "name": 1, "owner_id": 1, "location_id": 1}).sort("name", 1).to_list(length=None)
    return [{k: doc[k] for k in ("id", "name", "owner_id", "location_id") if k in doc} for doc in classes]


@admin_router.put("/classes/{class_id}/location")
async def assign_class_location(class_id: str, body: ClassAssignmentRequest, admin: dict = Depends(require_admin)) -> dict:
    db = mongo.database
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            class_item = await db["classes"].find_one(
                {"id": class_id, "owner_id": body.owner_id}, session=db_session
            )
            location = await db["classroom_locations"].find_one(
                {"id": body.location_id, "active": True}, session=db_session
            )
            if class_item is None:
                raise HTTPException(status_code=404, detail="Class not found")
            if location is None:
                raise HTTPException(status_code=422, detail="Choose an active classroom location")
            await db["classes"].update_one(
                {"id": class_id, "owner_id": body.owner_id},
                {"$set": {"location_id": location["id"], "updated_at": datetime.now(timezone.utc).isoformat()},
                 "$inc": {"location_revision": 1}},
                session=db_session,
            )
            await db["location_audit"].insert_one({
                "id": token_hex(16), "actor_id": admin["id"], "action": "assign_class",
                "location_id": location["id"], "class_id": class_id,
                "changed_fields": ["class.location_id"], "timestamp": datetime.now(timezone.utc),
            }, session=db_session)
    return {"class_id": class_id, "location": {"id": location["id"], "name": location["name"], "building": location["building"], "room_number": location["room_number"]}}


@attendance_router.post("/location-verifications", response_model=LocationVerificationResponse)
async def verify_location(body: LocationVerificationRequest, staff: dict = Depends(require_staff)) -> LocationVerificationResponse:
    try:
        proof, expires_at = await issue_location_proof(mongo.database, staff, body)
    except HTTPException as error:
        # Keep response reason codes safe and omit all private geofence values.
        reasons = {
            "Location is stale": "stale_location",
            "Location accuracy is too low": "poor_accuracy",
            "Outside the assigned classroom": "outside_classroom",
            "Classroom location is not assigned": "location_unassigned",
            "Assigned classroom is unavailable": "location_unavailable",
        }
        raise HTTPException(status_code=error.status_code, detail=reasons.get(error.detail, "verification_failed")) from error
    return LocationVerificationResponse(verified=True, reason="verified", proof=proof, expires_at=expires_at)


@attendance_router.post("/active-sessions", response_model=ActiveSessionResponse, status_code=status.HTTP_201_CREATED)
async def start_active_session(body: ActiveSessionStartRequest, staff: dict = Depends(require_staff)) -> ActiveSessionResponse:
    db = mongo.database
    now = datetime.now(timezone.utc)
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            proof_record = await validate_location_proof(
                db, staff, body.class_id, body.verification_proof, consume=True, session=db_session,
            )
            class_item, location = await resolve_staff_class(db, staff, body.class_id, db_session)
            subjects = class_item.get("subjects", [])
            if subjects and body.subject not in subjects:
                raise HTTPException(status_code=422, detail="Choose a subject assigned to this class")
            active_id = f"as_{token_hex(16)}"
            expires_at = now + timedelta(hours=4)
            await db["active_attendance_sessions"].insert_one({
                "id": active_id,
                "owner_id": staff["id"],
                "user_id": staff["id"],
                "class_id": class_item["id"],
                "subject": body.subject,
                "lecture": body.lecture,
                "date": body.date,
                "start_time": body.start_time,
                "schedule_key": body.schedule_key,
                "location_id": location["id"],
                "location_revision": location.get("revision", 0),
                "class_location_version": class_item.get("location_revision", 0),
                "location_verified_at": proof_record["issued_at"],
                "location_proof_expires_at": proof_record["expires_at"],
                "location_accuracy_band": proof_record["accuracy_band"],
                "status": "active",
                "started_at": now,
                "expires_at": expires_at,
            }, session=db_session)
    return ActiveSessionResponse(id=active_id, expires_at=expires_at)


@attendance_router.post("/active-sessions/{active_session_id}/verify", response_model=ActiveSessionResponse)
async def reverify_active_session(
    active_session_id: str,
    verification_proof: str,
    staff: dict = Depends(require_staff),
) -> ActiveSessionResponse:
    db = mongo.database
    now = datetime.now(timezone.utc)
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            active = await db["active_attendance_sessions"].find_one({
                "id": active_session_id, "owner_id": staff["id"], "user_id": staff["id"],
                "status": "active", "expires_at": {"$gt": now},
            }, session=db_session)
            if active is None:
                raise HTTPException(status_code=403, detail="Active classroom session has expired")
            class_item, location = await resolve_staff_class(db, staff, active["class_id"], db_session)
            if (
                active.get("location_id") != location["id"]
                or active.get("location_revision", 0) != location.get("revision", 0)
                or active.get("class_location_version", 0) != class_item.get("location_revision", 0)
            ):
                raise HTTPException(status_code=409, detail="Classroom assignment changed; end this session and start a new one")
            proof_record = await validate_location_proof(
                db, staff, active["class_id"], verification_proof, consume=True, session=db_session,
            )
            await db["active_attendance_sessions"].update_one(
                {"id": active_session_id, "status": "active"},
                {"$set": {
                    "location_id": proof_record["location_id"],
                    "location_verified_at": proof_record["issued_at"],
                    "location_proof_expires_at": proof_record["expires_at"],
                    "location_accuracy_band": proof_record["accuracy_band"],
                    "location_revision": proof_record["location_revision"],
                    "class_location_version": proof_record["class_location_version"],
                }}, session=db_session,
            )
            expires_at = active["expires_at"]
    return ActiveSessionResponse(id=active_session_id, expires_at=expires_at)
