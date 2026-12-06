from datetime import datetime, timezone
from secrets import token_hex

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.auth import get_current_user
from app.core.database import mongo
from app.core.errors import DuplicateKeyError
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
    student = await mongo.database["students"].find_one(student_filter)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    if student.get("faceRegistered"):
        face_recognition.delete(student_id)
    result = await mongo.database["students"].delete_one(student_filter)
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Student not found")


@router.get("/classes", response_model=list[ClassResponse])
async def list_classes(current_user: dict = Depends(get_current_user)) -> list[ClassResponse]:
    cursor = mongo.database["classes"].find(_owner_filter(current_user)).sort("name", 1)
    documents = await cursor.to_list(length=None)
    return [ClassResponse(**_clean(document)) for document in documents]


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
    return ClassResponse(**_clean(document))


@router.get("/classes/{class_id}", response_model=ClassResponse)
async def get_class(
    class_id: str,
    current_user: dict = Depends(get_current_user),
) -> ClassResponse:
    document = await mongo.database["classes"].find_one({**_owner_filter(current_user), "id": class_id})
    if document is None:
        raise HTTPException(status_code=404, detail="Class not found")
    return ClassResponse(**_clean(document))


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
    return ClassResponse(**_clean(document))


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
    current_user: dict = Depends(get_current_user),
) -> SessionResponse:
    owner = _owner_filter(current_user)
    class_item = await mongo.database["classes"].find_one({**owner, "id": request.classId})
    if class_item is None:
        raise HTTPException(status_code=422, detail="Choose a class that belongs to your account")
    for record in request.records:
        student = await mongo.database["students"].find_one({
            **owner,
            "id": record.studentId,
            "classId": request.classId,
        })
        if student is None:
            raise HTTPException(
                status_code=422,
                detail="Session records must refer to students in the selected class",
            )
    if request.scheduleKey:
        existing = await mongo.database["sessions"].find_one({
            **owner,
            "scheduleKey": request.scheduleKey,
        })
        if existing is not None:
            raise HTTPException(status_code=409, detail="This scheduled session was already recorded")

    document = {
        "id": f"ss{token_hex(12)}",
        **request.model_dump(),
        "owner_id": current_user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    await mongo.database["sessions"].insert_one(document)
    for record in request.records:
        student = await mongo.database["students"].find_one({
            **owner,
            "id": record.studentId,
        })
        if student is None:
            continue
        attendance = dict(student.get("attendance", {}))
        previous = attendance.get(request.subject, {"conducted": 0, "attended": 0})
        attendance[request.subject] = {
            "conducted": previous["conducted"] + 1,
            "attended": previous["attended"] + (
                1 if record.status in ("present", "late") else 0
            ),
        }
        await mongo.database["students"].update_one(
            {**owner, "id": record.studentId},
            {"$set": {"attendance": attendance}},
        )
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
    current_user: dict = Depends(get_current_user),
) -> SessionResponse:
    collection = mongo.database["sessions"]
    result = await collection.update_one(
        {**_owner_filter(current_user), "id": session_id},
        {"$set": {**request.model_dump(), "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Session not found")
    document = await collection.find_one({**_owner_filter(current_user), "id": session_id})
    return SessionResponse(**_clean(document))


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
) -> None:
    result = await mongo.database["sessions"].delete_one({
        **_owner_filter(current_user),
        "id": session_id,
    })
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Session not found")


@router.post("/migrate-local-storage")
async def migrate_local_storage(
    request: MigrationRequest,
    current_user: dict = Depends(get_current_user),
) -> dict[str, int]:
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
            "attendance": dict(legacy.get("attendance", {})),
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
