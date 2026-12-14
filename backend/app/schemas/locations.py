from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class LocationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    building: str = Field(min_length=1, max_length=100)
    room_number: str = Field(min_length=1, max_length=40)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_meters: int = Field(ge=10, le=500)
    max_accuracy_meters: int = Field(default=50, ge=5, le=100)
    active: bool = True

    @field_validator("name", "building", "room_number")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class LocationUpdate(LocationCreate):
    active: bool


class LocationResponse(LocationCreate):
    id: str
    created_by: str
    created_at: datetime
    updated_at: datetime


class LocationSummary(BaseModel):
    id: str
    name: str
    building: str
    room_number: str


class LocationVerificationRequest(BaseModel):
    class_id: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    accuracy_meters: float = Field(gt=0, le=10000, allow_inf_nan=False)
    timestamp: datetime


class LocationVerificationResponse(BaseModel):
    verified: bool
    reason: str
    proof: str | None = None
    expires_at: datetime | None = None


class ActiveSessionStartRequest(BaseModel):
    class_id: str = Field(min_length=1, max_length=100)
    subject: str = Field(min_length=1, max_length=150)
    lecture: str = Field(min_length=1, max_length=150)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time: str = Field(min_length=1, max_length=20)
    schedule_key: str | None = None
    verification_proof: str = Field(min_length=20, max_length=200)


class ActiveSessionResponse(BaseModel):
    id: str
    expires_at: datetime


class ClassAssignmentRequest(BaseModel):
    owner_id: str = Field(min_length=1, max_length=100)
    location_id: str = Field(min_length=1, max_length=100)


class ClassLocationResponse(BaseModel):
    id: str
    name: str
    location: LocationSummary | None = None


class LocationAuditResponse(BaseModel):
    id: str
    actor_id: str
    action: str
    location_id: str
    changed_fields: list[str]
    timestamp: datetime
