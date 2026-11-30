"""Face registration and recognition endpoints."""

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

router = APIRouter(prefix="/faces", tags=["Face recognition"])


@router.post("/register", response_model=FaceRegistrationResponse)
async def register_face(
    request: FaceImageRequest,
    _: dict = Depends(get_current_user),
) -> FaceRegistrationResponse:
    try:
        image = face_recognition.decode_image(request.image_data)
        face_recognition.register(request.student_id, image)
    except FaceInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    return FaceRegistrationResponse(student_id=request.student_id, registered=True)


@router.post("/recognize", response_model=FaceRecognitionResponse)
async def recognize_faces(
    request: FaceRecognitionRequest,
    _: dict = Depends(get_current_user),
) -> FaceRecognitionResponse:
    try:
        image = face_recognition.decode_image(request.image_data)
        matches = face_recognition.recognize(image)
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
    _: dict = Depends(get_current_user),
) -> None:
    face_recognition.delete(student_id)
