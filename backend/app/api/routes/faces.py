"""Face registration and recognition endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from app.api.auth import get_current_user, require_staff

from app.schemas.faces import (
    FaceImageRequest,
    FaceMatchResponse,
    FaceRecognitionRequest,
    FaceRecognitionResponse,
    FaceRegistrationResponse,
)
from app.services.face_recognition import FaceInputError, face_recognition
from app.core.config import settings
from app.core.database import mongo
from app.services.geofence import validate_active_attendance_session

router = APIRouter(prefix="/faces", tags=["Face recognition"])


@router.post("/register", response_model=FaceRegistrationResponse)
async def register_face(
    request: FaceImageRequest,
    current_user: dict = Depends(get_current_user),
) -> FaceRegistrationResponse:
    if not settings.face_enrollment_enabled:
        raise HTTPException(
            status_code=503,
            detail="Face enrollment is disabled. Set ENABLE_FACE_ENROLLMENT=true after confirming MongoDB template storage and backups.",
        )
    if not request.consent:
        raise HTTPException(status_code=400, detail="Biometric consent is required")
    student = await mongo.database["students"].find_one({"id": request.student_id, "owner_id": current_user["id"]})
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    try:
        image = face_recognition.decode_image(request.image_data)
        face = face_recognition.extract_template(image)
    except FaceInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    now = datetime.now(timezone.utc)
    template = {
        "_id": request.student_id,
        "student_id": request.student_id,
        "owner_id": current_user["id"],
        "face": face.tobytes(),
        "created_at": now,
    }
    student_filter = {"id": request.student_id, "owner_id": current_user["id"]}
    try:
        async with mongo.client.start_session() as db_session:
            async with await db_session.start_transaction():
                await mongo.database["face_templates"].replace_one(
                    {"_id": request.student_id, "owner_id": current_user["id"]},
                    template,
                    upsert=True,
                    session=db_session,
                )
                result = await mongo.database["students"].update_one(
                    student_filter,
                    {"$set": {
                        "faceRegistered": True,
                        "faceConsentAt": now.isoformat(),
                        "faceConsentVersion": settings.face_consent_version,
                    }},
                    session=db_session,
                )
                if result.matched_count == 0:
                    raise HTTPException(status_code=404, detail="Student not found")
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=409,
            detail="A face template for this student could not be updated",
        ) from error

    face_recognition.set_template(request.student_id, face)
    return FaceRegistrationResponse(student_id=request.student_id, registered=True)


@router.post("/recognize", response_model=FaceRecognitionResponse)
async def recognize_faces(
    request: FaceRecognitionRequest,
    current_user: dict = Depends(require_staff),
) -> FaceRecognitionResponse:
    try:
        await validate_active_attendance_session(
            mongo.database, current_user, request.class_id, request.active_session_id,
        )
        image = face_recognition.decode_image(request.image_data)
        recognized = face_recognition.recognize(
            image,
            similarity_threshold=request.similarity_threshold,
            min_face_size=request.min_face_size,
        )
        roster_students = await mongo.database["students"].find(
            {"owner_id": current_user["id"], "classId": request.class_id}, {"id": 1}
        ).to_list(length=None)
        roster_ids = {student["id"] for student in roster_students}
        off_roster_count = sum(
            match.student_id is not None and match.student_id not in roster_ids
            for match in recognized
        )
        matches = [
            match for match in recognized
            if match.student_id is None or match.student_id in roster_ids
        ]
    except FaceInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    results = [
        FaceMatchResponse(
            student_id=match.student_id,
            confidence=match.confidence,
            box=match.box,
        )
        for match in matches
    ]
    return FaceRecognitionResponse(
        matches=results,
        unknown_count=sum(match.student_id is None for match in matches) + off_roster_count,
    )


@router.delete("/my-data", status_code=204)
async def delete_my_biometric_data(current_user: dict = Depends(get_current_user)) -> None:
    owner_filter = {"owner_id": current_user["id"]}
    database = mongo.database
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            templates = await database["face_templates"].find(
                owner_filter,
                {"student_id": 1},
                session=db_session,
            ).to_list(length=None)
            await database["face_templates"].delete_many(owner_filter, session=db_session)
            await database["students"].update_many(
                owner_filter,
                {"$set": {"faceRegistered": False}, "$unset": {
                    "faceConsentAt": "",
                    "faceConsentVersion": "",
                }},
                session=db_session,
            )
    for template in templates:
        face_recognition.delete(template["student_id"])


@router.delete("/{student_id}", status_code=204)
async def delete_face(
    student_id: str,
    current_user: dict = Depends(get_current_user),
) -> None:
    student_filter = {"id": student_id, "owner_id": current_user["id"]}
    async with mongo.client.start_session() as db_session:
        async with await db_session.start_transaction():
            student = await mongo.database["students"].find_one(student_filter, session=db_session)
            if student is None:
                raise HTTPException(status_code=404, detail="Student not found")
            await mongo.database["face_templates"].delete_one(
                {"_id": student_id, "owner_id": current_user["id"]},
                session=db_session,
            )
            await mongo.database["students"].update_one(
                student_filter,
                {"$set": {"faceRegistered": False}, "$unset": {
                    "faceConsentAt": "",
                    "faceConsentVersion": "",
                }},
                session=db_session,
            )
    face_recognition.delete(student_id)
