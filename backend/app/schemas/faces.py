"""Request and response models for face registration and recognition."""

from pydantic import BaseModel, Field


class FaceImageRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    image_data: str = Field(min_length=1, max_length=6_000_000)
    consent: bool = False


class FaceRecognitionRequest(BaseModel):
    image_data: str = Field(min_length=1, max_length=6_000_000)


class FaceRegistrationResponse(BaseModel):
    student_id: str
    registered: bool
    storage: str = "local-disk"


class FaceMatchResponse(BaseModel):
    student_id: str | None
    confidence: float
    box: tuple[int, int, int, int]


class FaceRecognitionResponse(BaseModel):
    matches: list[FaceMatchResponse]
    unknown_count: int
