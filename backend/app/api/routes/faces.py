"""Face registration and recognition endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user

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

router = APIRouter(prefix="/faces", tags=["Face recognition"])


@router.post("/register", response_model=FaceRegistrationResponse)
async def register_face(
    request: FaceImageRequest,
    current_user: dict = Depends(get_current_user),
) -> FaceRegistrationResponse:
    if not settings.face_enrollment_enabled:
        raise HTTPException(
            status_code=503,
            detail="Face enrollment is disabled. Set ENABLE_FACE_ENROLLMENT=true after configuring a private FACE_TEMPLATE_DIR.",
        )
    if not request.consent:
        raise HTTPException(status_code=400, detail="Biometric consent is required")
    student = await mongo.database["students"].find_one({"id": request.student_id, "owner_id": current_user["id"]})
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    try:
        image = face_recognition.decode_image(request.image_data)
        face_recognition.register(request.student_id, image)
    except FaceInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    await mongo.database["students"].update_one(
        {"id": request.student_id, "owner_id": current_user["id"]},
        {"$set": {"faceRegistered": True,
                  "faceConsentAt": datetime.now(timezone.utc).isoformat(),
                  "faceConsentVersion": settings.face_consent_version}},
    )
    return FaceRegistrationResponse(student_id=request.student_id, registered=True)


@router.post("/recognize", response_model=FaceRecognitionResponse)
async def recognize_faces(
    request: FaceRecognitionRequest,
    current_user: dict = Depends(get_current_user),
) -> FaceRecognitionResponse:
    try:
        image = face_recognition.decode_image(request.image_data)
        recognized = face_recognition.recognize(image)
        owned_students = await mongo.database["students"].find(
            {"owner_id": current_user["id"]}, {"id": 1}
        ).to_list(length=None)
        owned_ids = {student["id"] for student in owned_students}
        matches = [match for match in recognized if match.student_id is None or match.student_id in owned_ids]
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
        unknown_count=sum(match.student_id is None for match in matches),
    )


@router.delete("/{student_id}", status_code=204)
async def delete_face(
    student_id: str,
    current_user: dict = Depends(get_current_user),
) -> None:
    student = await mongo.database["students"].find_one({"id": student_id, "owner_id": current_user["id"]})
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    face_recognition.delete(student_id)
    await mongo.database["students"].update_one({"id": student_id, "owner_id": current_user["id"]},
        {"$set": {"faceRegistered": False}, "$unset": {"faceConsentAt": "", "faceConsentVersion": ""}})


@router.delete("/my-data", status_code=204)
async def delete_my_biometric_data(current_user: dict = Depends(get_current_user)) -> None:
    students = await mongo.database["students"].find({"owner_id": current_user["id"]}, {"id": 1}).to_list(length=None)
    for student in students:
        face_recognition.delete(student["id"])
    await mongo.database["students"].update_many({"owner_id": current_user["id"]},
        {"$set": {"faceRegistered": False}, "$unset": {"faceConsentAt": "", "faceConsentVersion": ""}})
