from datetime import datetime, timezone
from secrets import token_hex

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.api.auth import get_current_user, require_staff
from app.core.database import mongo
from app.services.face_recognition import face_recognition
from app.schemas.attendance import (
    ClassCreate,
    ClassResponse,
    ClassUpdate,
    FaceRegistrationStatus,
    SessionCreate,
    SessionResponse,
    SessionUpdate,
    MigrationRequest,
    StudentCreate,
    StudentResponse,
    StudentUpdate,
)
from app.services.geofence import validate_active_attendance_session

router = APIRouter(prefix="/attendance", tags=["Attendance data"])


def _clean(document: dict) -> dict:
    document = dict(document)
    document.pop("_id", None)
    document.pop("owner_id", None)
    document.pop("created_at", None)
    document.pop("updated_at", None)
    return document


def _owner_filter(current_user: dict) -> dict:
    return {"owner_id": current_user["id"]}


async def _validate_session_students(
    database,
    owner: dict,
    class_id: str,
    records: list[dict],
    session,
) -> None:
    student_ids = {record["studentId"] for record in records}
    if not student_ids:
        return
    cursor = database["students"].find(
        {
            **owner,
            "classId": class_id,
            "id": {"$in": list(student_ids)},
        },
        {"id": 1},
        session=session,
    )
    students = await cursor.to_list(length=None)
    if {student["id"] for student in students} != student_ids:
        raise HTTPException(
            status_code=422,
            detail="Session records must refer to students in the selected class",
        )


def _attendance_counts(records: list[dict]) -> dict[str, int]:
    return {
        status: sum(record["status"] == status for record in records)
        for status in ("present", "late", "absent", "excused")
    }


async def _session_attendance_summary(
    database,
    owner: dict,
    class_id: str,
    student_id: str,
    session,
) -> dict[str, dict[str, int]]:
    cursor = database["sessions"].find(
        {**owner, "classId": class_id, "records.studentId": student_id},
        {"subject": 1, "records": 1},
        session=session,
    )
    sessions = await cursor.to_list(length=None)
    attendance: dict[str, dict[str, int]] = {}
    for session_document in sessions:
        student_records = [
            record
            for record in session_document.get("records", [])
            if record.get("studentId") == student_id
        ]
        if not student_records:
            continue
        subject = session_document["subject"]
        summary = attendance.setdefault(subject, {"conducted": 0, "attended": 0})
        summary["conducted"] += 1
        # Count malformed legacy duplicates once; a duplicate counts as attended
        # only when every recorded status marks attendance. New writes reject them.
        if all(record["status"] in ("present", "late") for record in student_records):
            summary["attended"] += 1
    return attendance


async def _ensure_attendance_baseline(
    database,
    owner: dict,
    student_id: str,
    session,
) -> None:
    """Keep pre-ledger historical totals that cannot be inferred from session records."""
    student_filter = {**owner, "id": student_id}
    student = await database["students"].find_one(student_filter, session=session)
    if student is None or "attendanceBaseline" in student:
        return

    existing = student.get("attendance", {})
    recorded = await _session_attendance_summary(
        database, owner, student["classId"], student_id, session
    )
    baseline = {}
    for subject in set(existing) | set(recorded):
        previous = existing.get(subject, {})
        current = recorded.get(subject, {})
        conducted = max(0, int(previous.get("conducted", 0)) - current.get("conducted", 0))
        attended = max(0, int(previous.get("attended", 0)) - current.get("attended", 0))
        if conducted or attended:
            baseline[subject] = {"conducted": conducted, "attended": min(attended, conducted)}

    await database["students"].update_one(
        student_filter,
        {"$set": {"attendanceBaseline": baseline}},
        session=session,
    )


async def _recalculate_student_attendance(
    database,
    owner: dict,
    student_id: str,
    session,
) -> None:
    """Rebuild a student's summary from session records and preserved legacy totals."""
    student_filter = {**owner, "id": student_id}
    student = await database["students"].find_one(student_filter, session=session)
    if student is None:
        return
    recorded = await _session_attendance_summary(
        database, owner, student["classId"], student_id, session
    )
    attendance = {}
    baseline = student.get("attendanceBaseline", {})
    for subject in set(baseline) | set(recorded):
        historical = baseline.get(subject, {})
        current = recorded.get(subject, {})
        conducted = int(historical.get("conducted", 0)) + current.get("conducted", 0)
        attended = int(historical.get("attended", 0)) + current.get("attended", 0)
        if conducted or attended:
            attendance[subject] = {"conducted": conducted, "attended": attended}

    await database["students"].update_one(
        student_filter,
        {"$set": {"attendance": attendance}},
        session=session,
    )


def _duplicate_student_error(error: DuplicateKeyError) -> HTTPException:
    fields = (error.details or {}).get("keyPattern", {})
    if "email" in fields:
        detail = "A student with this email already exists"
    elif "rollNumber" in fields:
        detail = "This roll number is already used in the selected class"
    else:
        detail = "A student with these details already exists"
    return HTTPException(status_code=409, detail=detail)


async def _ensure_indexes() -> None:
    await mongo.database["users"].create_index("email", unique=True)
    await mongo.database["students"].create_index([("owner_id", 1), ("id", 1)], unique=True)
    await mongo.database["students"].create_index([("owner_id", 1), ("studentCode", 1)], unique=True)
    await mongo.database["students"].create_index(
        [("owner_id", 1), ("email", 1)],
        unique=True,
    )
    await mongo.database["students"].create_index(
        [("owner_id", 1), ("classId", 1), ("rollNumber", 1)],
        unique=True,
    )
    await mongo.database["classes"].create_index([("owner_id", 1), ("id", 1)], unique=True)
    await mongo.database["sessions"].create_index([("owner_id", 1), ("id", 1)], unique=True)
    await mongo.database["sessions"].create_index([("owner_id", 1), ("scheduleKey", 1)], sparse=True)


async def ensure_indexes() -> None:
    await _ensure_indexes()


async def _class_response(document: dict) -> ClassResponse:
    clean = _clean(document)
    location_id = document.get("location_id")
    if location_id:
        location = await mongo.database["classroom_locations"].find_one(
            {"id": location_id, "active": True}, {"building": 1, "room_number": 1}
        )
        if location:
            clean["classroom"] = f"{location['building']} · {location['room_number']}"
    return ClassResponse(**clean)


@router.get("/students", response_model=list[StudentResponse])
async def list_students(current_user: dict = Depends(get_current_user)) -> list[StudentResponse]:
    cursor = mongo.database["students"].find(_owner_filter(current_user)).sort("studentCode", 1)
    documents = await cursor.to_list(length=None)
    return [StudentResponse(**_clean(document)) for document in documents]


@router.post("/students", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def create_student(
    request: StudentCreate,
    current_user: dict = Depends(get_current_user),
) -> StudentResponse:
    owner = _owner_filter(current_user)
    class_item = await mongo.database["classes"].find_one({
        **owner,
        "id": request.classId,
    })
    if class_item is None:
        raise HTTPException(status_code=422, detail="Choose a class that belongs to your account")
    existing = await mongo.database["students"].find(owner).to_list(length=None)
    highest = 0
    for document in existing:
        try:
            highest = max(highest, int(document["studentCode"].removeprefix("STU-")))
        except (KeyError, ValueError):
            continue

    now = datetime.now(timezone.utc).isoformat()
    student = {
        "id": f"s{token_hex(12)}",
        "studentCode": f"STU-{highest + 1:03d}",
        "name": request.name.strip(),
        "email": request.email.strip().lower(),
        "classId": request.classId,
        "rollNumber": request.rollNumber.strip(),
        "registeredOn": datetime.now(timezone.utc).date().isoformat(),
        "faceRegistered": False,
        "attendance": {},
        "owner_id": current_user["id"],
        "created_at": now,
        "updated_at": now,
    }
    try:
        await mongo.database["students"].insert_one(student)
    except DuplicateKeyError as error:
        raise _duplicate_student_error(error) from error
    return StudentResponse(**_clean(student))


@router.get("/students/{student_id}", response_model=StudentResponse)
async def get_student(
    student_id: str,
    current_user: dict = Depends(get_current_user),
) -> StudentResponse:
    document = await mongo.database["students"].find_one({**_owner_filter(current_user), "id": student_id})
    if document is None:
        raise HTTPException(status_code=404, detail="Student not found")
    return StudentResponse(**_clean(document))


@router.put("/students/{student_id}", response_model=StudentResponse)
async def update_student(
    student_id: str,
    request: StudentUpdate,
    current_user: dict = Depends(get_current_user),
) -> StudentResponse:
    collection = mongo.database["students"]
    class_item = await mongo.database["classes"].find_one({
        **_owner_filter(current_user),
        "id": request.classId,
    })
    if class_item is None:
        raise HTTPException(status_code=422, detail="Choose a class that belongs to your account")
    existing = await collection.find_one({**_owner_filter(current_user), "id": student_id})
    if existing is None:
        raise HTTPException(status_code=404, detail="Student not found")
    class_changed = existing["classId"] != request.classId
    changes = {
        "name": request.name.strip(),
        "email": request.email.strip().lower(),
        "classId": request.classId,
        "rollNumber": request.rollNumber.strip(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if class_changed:
        changes["attendance"] = {}
        changes["attendanceBaseline"] = {}
    if request.faceRegistered is not None:
        changes["faceRegistered"] = request.faceRegistered
    try:
        await collection.update_one(
            {**_owner_filter(current_user), "id": student_id},
            {"$set": changes},
        )
    except DuplicateKeyError as error:
        raise _duplicate_student_error(error) from error
    document = await collection.find_one({**_owner_filter(current_user), "id": student_id})
    return StudentResponse(**_clean(document))


@router.patch("/students/{student_id}/face", response_model=StudentResponse)
async def set_face_registered(
    student_id: str,
    request: FaceRegistrationStatus,
    current_user: dict = Depends(get_current_user),
) -> StudentResponse:
    collection = mongo.database["students"]
    result = await collection.update_one(
        {**_owner_filter(current_user), "id": student_id},
        {"$set": {
            "faceRegistered": request.faceRegistered,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Student not found")
    document = await collection.find_one({**_owner_filter(current_user), "id": student_id})
    return StudentResponse(**_clean(document))


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(
    student_id: str,
    current_user: dict = Depends(get_current_user),
) -> None:
    student_filter = {**_owner_filter(current_user), "id": student_id}
    database = mongo.database
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            student = await database["students"].find_one(student_filter, session=db_session)
            if student is None:
                raise HTTPException(status_code=404, detail="Student not found")
            await database["face_templates"].delete_one(
                {"_id": student_id, "owner_id": current_user["id"]},
                session=db_session,
            )
            result = await database["students"].delete_one(student_filter, session=db_session)
            if result.deleted_count == 0:
                raise HTTPException(status_code=404, detail="Student not found")
    face_recognition.delete(student_id)


@router.get("/classes", response_model=list[ClassResponse])
async def list_classes(current_user: dict = Depends(get_current_user)) -> list[ClassResponse]:
    cursor = mongo.database["classes"].find(_owner_filter(current_user)).sort("name", 1)
    documents = await cursor.to_list(length=None)
    return [await _class_response(document) for document in documents]


@router.post("/classes", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
async def create_class(
    request: ClassCreate,
    current_user: dict = Depends(get_current_user),
) -> ClassResponse:
    document = {
        "id": f"c{token_hex(12)}",
        "name": request.name.strip(),
        "teacherId": request.teacherId,
        "teacherName": request.teacherName.strip(),
        "subjects": list(dict.fromkeys(subject.strip() for subject in request.subjects if subject.strip())),
        "schedule": [slot.model_dump() for slot in request.schedule],
        "owner_id": current_user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    await mongo.database["classes"].insert_one(document)
    return await _class_response(document)


@router.get("/classes/{class_id}", response_model=ClassResponse)
async def get_class(
    class_id: str,
    current_user: dict = Depends(get_current_user),
) -> ClassResponse:
    document = await mongo.database["classes"].find_one({**_owner_filter(current_user), "id": class_id})
    if document is None:
        raise HTTPException(status_code=404, detail="Class not found")
    return await _class_response(document)


@router.put("/classes/{class_id}", response_model=ClassResponse)
async def update_class(
    class_id: str,
    request: ClassUpdate,
    current_user: dict = Depends(get_current_user),
) -> ClassResponse:
    collection = mongo.database["classes"]
    changes = {
        "name": request.name.strip(),
        "teacherId": request.teacherId,
        "teacherName": request.teacherName.strip(),
        "subjects": list(dict.fromkeys(subject.strip() for subject in request.subjects if subject.strip())),
        "schedule": [slot.model_dump() for slot in request.schedule],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await collection.update_one(
        {**_owner_filter(current_user), "id": class_id},
        {"$set": changes},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Class not found")
    document = await collection.find_one({**_owner_filter(current_user), "id": class_id})
    return await _class_response(document)


@router.delete("/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_class(
    class_id: str,
    current_user: dict = Depends(get_current_user),
) -> None:
    student = await mongo.database["students"].find_one({
        **_owner_filter(current_user),
        "classId": class_id,
    })
    if student is not None:
        raise HTTPException(
            status_code=409,
            detail="Move or remove students before deleting this class",
        )
    session_record = await mongo.database["sessions"].find_one({
        **_owner_filter(current_user),
        "classId": class_id,
    })
    if session_record is not None:
        raise HTTPException(
            status_code=409,
            detail="This class has attendance history and cannot be deleted",
        )
    result = await mongo.database["classes"].delete_one({
        **_owner_filter(current_user),
        "id": class_id,
    })
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Class not found")


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(current_user: dict = Depends(get_current_user)) -> list[SessionResponse]:
    cursor = mongo.database["sessions"].find(_owner_filter(current_user)).sort(
        [("date", -1), ("startTime", -1)]
    )
    documents = await cursor.to_list(length=None)
    return [SessionResponse(**_clean(document)) for document in documents]


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    request: SessionCreate,
    current_user: dict = Depends(require_staff),
) -> SessionResponse:
    owner = _owner_filter(current_user)
    document = {
        "id": f"ss{token_hex(12)}",
        **request.model_dump(exclude={"activeSessionId"}),
        "owner_id": current_user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    database = mongo.database
    try:
        async with mongo.client.start_session() as db_session:
            async with await db_session.start_transaction():
                class_item = await database["classes"].find_one(
                    {**owner, "id": request.classId},
                    session=db_session,
                )
                if class_item is None:
                    raise HTTPException(
                        status_code=422,
                        detail="Choose a class that belongs to your account",
                    )
                active_session = await validate_active_attendance_session(
                    database, current_user, request.classId,
                    request.activeSessionId or "", session=db_session,
                )
                if any((
                    request.subject != active_session.get("subject"),
                    request.lecture != active_session.get("lecture"),
                    request.date != active_session.get("date"),
                    request.startTime != active_session.get("start_time"),
                    request.scheduleKey != active_session.get("schedule_key"),
                )):
                    raise HTTPException(status_code=403, detail="Attendance does not match the verified active session")
                document.update({
                    "location_id": active_session["location_id"],
                    "locationVerifiedAt": active_session["location_verified_at"],
                    "locationAccuracyBand": active_session["location_accuracy_band"],
                    "verified_by": current_user["id"],
                })
                records = document["records"]
                await _validate_session_students(
                    database, owner, request.classId, records, db_session
                )
                if request.scheduleKey:
                    existing = await database["sessions"].find_one(
                        {**owner, "scheduleKey": request.scheduleKey},
                        session=db_session,
                    )
                    if existing is not None:
                        raise HTTPException(
                            status_code=409,
                            detail="This scheduled session was already recorded",
                        )
                for student_id in {record["studentId"] for record in records}:
                    await _ensure_attendance_baseline(
                        database, owner, student_id, db_session
                    )
                await database["sessions"].insert_one(document, session=db_session)
                await database["active_attendance_sessions"].update_one(
                    {"id": active_session["id"], "status": "active"},
                    {"$set": {"status": "completed", "completed_at": datetime.now(timezone.utc), "attendance_session_id": document["id"]}},
                    session=db_session,
                )
                for student_id in {record["studentId"] for record in records}:
                    await _recalculate_student_attendance(
                        database, owner, student_id, db_session
                    )
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=409,
            detail="This scheduled session was already recorded",
        ) from error
    return SessionResponse(**_clean(document))


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
) -> SessionResponse:
    document = await mongo.database["sessions"].find_one({
        **_owner_filter(current_user),
        "id": session_id,
    })
    if document is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionResponse(**_clean(document))


@router.put("/sessions/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    request: SessionUpdate,
    current_user: dict = Depends(require_staff),
) -> SessionResponse:
    owner = _owner_filter(current_user)
    database = mongo.database
    session_filter = {**owner, "id": session_id}
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            existing = await database["sessions"].find_one(
                session_filter, session=db_session
            )
            if existing is None:
                raise HTTPException(status_code=404, detail="Session not found")

            active_session = await validate_active_attendance_session(
                database, current_user, existing["classId"],
                request.activeSessionId or "", session=db_session,
            )

            old_records = existing.get("records", [])
            old_student_ids = [record["studentId"] for record in old_records]
            if request.records is None and len(old_student_ids) != len(set(old_student_ids)):
                raise HTTPException(
                    status_code=422,
                    detail="Replace duplicate session records before updating attendance totals",
                )
            records = (
                [record.model_dump() for record in request.records]
                if request.records is not None
                else old_records
            )
            counts = _attendance_counts(records)
            requested_counts = request.model_dump(exclude={"records", "activeSessionId"})
            if records and counts != requested_counts:
                raise HTTPException(
                    status_code=422,
                    detail="Session totals must match attendance records",
                )
            await _validate_session_students(
                database, owner, existing["classId"], records, db_session
            )
            affected_student_ids = {
                record["studentId"] for record in [*old_records, *records]
            }
            for student_id in affected_student_ids:
                await _ensure_attendance_baseline(
                    database, owner, student_id, db_session
                )

            changes = {
                **requested_counts,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "location_id": active_session["location_id"],
                "locationVerifiedAt": active_session["location_verified_at"],
                "locationAccuracyBand": active_session["location_accuracy_band"],
                "verified_by": current_user["id"],
            }
            if request.records is not None:
                changes["records"] = records
            await database["sessions"].update_one(
                session_filter,
                {"$set": changes},
                session=db_session,
            )
            updated = await database["sessions"].find_one(
                session_filter, session=db_session
            )
            for student_id in affected_student_ids:
                await _recalculate_student_attendance(
                    database, owner, student_id, db_session
                )
            document = updated
    return SessionResponse(**_clean(document))


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: dict = Depends(require_staff),
    active_session_id: str | None = None,
) -> None:
    owner = _owner_filter(current_user)
    database = mongo.database
    session_filter = {**owner, "id": session_id}
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            existing = await database["sessions"].find_one(
                session_filter, session=db_session
            )
            if existing is None:
                raise HTTPException(status_code=404, detail="Session not found")
            await validate_active_attendance_session(
                database, current_user, existing["classId"],
                active_session_id or "", session=db_session,
            )
            affected_student_ids = {
                record["studentId"] for record in existing.get("records", [])
            }
            for student_id in affected_student_ids:
                await _ensure_attendance_baseline(
                    database, owner, student_id, db_session
                )
            await database["sessions"].delete_one(
                session_filter, session=db_session
            )
            for student_id in affected_student_ids:
                await _recalculate_student_attendance(
                    database, owner, student_id, db_session
                )


@router.post("/migrate-local-storage")
async def migrate_local_storage(
    request: MigrationRequest,
    current_user: dict = Depends(get_current_user),
) -> dict[str, int]:
    if request.sessions or any(student.get("attendance") for student in request.students):
        raise HTTPException(
            status_code=403,
            detail="Attendance data must be recorded through verified attendance flows",
        )
    owner_id = current_user["id"]
    migrated = {"students": 0, "classes": 0, "sessions": 0}

    for legacy in request.classes:
        document = {
            "id": str(legacy["id"]),
            "name": str(legacy["name"]),
            "teacherId": str(legacy.get("teacherId", "")),
            "teacherName": str(legacy.get("teacherName", "")),
            "subjects": list(legacy.get("subjects", [])),
            "schedule": list(legacy.get("schedule", [])),
            "owner_id": owner_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        result = await mongo.database["classes"].update_one(
            {"owner_id": owner_id, "id": document["id"]},
            {"$set": document, "$setOnInsert": {"created_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )
        if result.upserted_id is not None or result.matched_count:
            migrated["classes"] += 1

    for legacy in request.students:
        document = {
            "id": str(legacy["id"]),
            "studentCode": str(legacy["studentCode"]),
            "name": str(legacy["name"]),
            "email": str(legacy["email"]),
            "classId": str(legacy["classId"]),
            "rollNumber": str(legacy["rollNumber"]),
            "registeredOn": str(legacy["registeredOn"]),
            "faceRegistered": bool(legacy.get("faceRegistered", False)),
            "attendance": {},
            "owner_id": owner_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        result = await mongo.database["students"].update_one(
            {"owner_id": owner_id, "id": document["id"]},
            {"$set": document, "$setOnInsert": {"created_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )
        if result.upserted_id is not None or result.matched_count:
            migrated["students"] += 1

    for legacy in request.sessions:
        document = {
            "id": str(legacy["id"]),
            "classId": str(legacy["classId"]),
            "subject": str(legacy["subject"]),
            "lecture": str(legacy["lecture"]),
            "date": str(legacy["date"]),
            "startTime": str(legacy["startTime"]),
            "scheduleKey": legacy.get("scheduleKey"),
            "present": int(legacy.get("present", 0)),
            "late": int(legacy.get("late", 0)),
            "absent": int(legacy.get("absent", 0)),
            "excused": int(legacy.get("excused", 0)),
            "records": list(legacy.get("records", [])),
            "owner_id": owner_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        result = await mongo.database["sessions"].update_one(
            {"owner_id": owner_id, "id": document["id"]},
            {"$set": document, "$setOnInsert": {"created_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )
        if result.upserted_id is not None or result.matched_count:
            migrated["sessions"] += 1

    return migrated
