from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ScheduleSlot(BaseModel):
    day: str = Field(min_length=3, max_length=3)
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    subject: str = Field(min_length=1, max_length=150)


class StudentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=254)
    classId: str = Field(min_length=1, max_length=100)
    rollNumber: str = Field(min_length=1, max_length=100)
    faceImage: str | None = None


class StudentUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=254)
    classId: str = Field(min_length=1, max_length=100)
    rollNumber: str = Field(min_length=1, max_length=100)
    faceRegistered: bool | None = None


class StudentResponse(BaseModel):
    id: str
    studentCode: str
    name: str
    email: str
    classId: str
    rollNumber: str
    registeredOn: str
    faceRegistered: bool = False
    attendance: dict[str, dict[str, int]] = Field(default_factory=dict)


class FaceRegistrationStatus(BaseModel):
    faceRegistered: bool


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    teacherId: str = ""
    teacherName: str = Field(default="", max_length=150)
    subjects: list[str] = Field(default_factory=list)
    schedule: list[ScheduleSlot] = Field(default_factory=list)


class ClassUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    teacherId: str = ""
    teacherName: str = Field(default="", max_length=150)
    subjects: list[str] = Field(default_factory=list)
    schedule: list[ScheduleSlot] = Field(default_factory=list)


class ClassResponse(BaseModel):
    id: str
    name: str
    teacherId: str = ""
    teacherName: str = ""
    subjects: list[str] = Field(default_factory=list)
    schedule: list[ScheduleSlot] = Field(default_factory=list)
    classroom: str | None = None


class SessionRecord(BaseModel):
    studentId: str
    status: Literal["present", "late", "absent", "excused"]


class SessionCreate(BaseModel):
    classId: str = Field(min_length=1, max_length=100)
    subject: str = Field(min_length=1, max_length=150)
    lecture: str = Field(min_length=1, max_length=150)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    startTime: str = Field(min_length=1, max_length=20)
    scheduleKey: str | None = None
    present: int = Field(ge=0)
    late: int = Field(ge=0)
    absent: int = Field(ge=0)
    excused: int = Field(ge=0)
    records: list[SessionRecord] = Field(default_factory=list)
    activeSessionId: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_records(self) -> "SessionCreate":
        student_ids = [record.studentId for record in self.records]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("A student can appear only once in a session")
        counts = {
            status: sum(record.status == status for record in self.records)
            for status in ("present", "late", "absent", "excused")
        }
        if self.records and any(
            counts[key] != getattr(self, key)
            for key in counts
        ):
            raise ValueError("Session totals must match attendance records")
        return self


class SessionUpdate(BaseModel):
    present: int = Field(ge=0)
    late: int = Field(ge=0)
    absent: int = Field(ge=0)
    excused: int = Field(ge=0)
    records: list[SessionRecord] | None = None
    activeSessionId: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_records(self) -> "SessionUpdate":
        if self.records is None:
            return self
        student_ids = [record.studentId for record in self.records]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("A student can appear only once in a session")
        counts = {
            status: sum(record.status == status for record in self.records)
            for status in ("present", "late", "absent", "excused")
        }
        if any(counts[key] != getattr(self, key) for key in counts):
            raise ValueError("Session totals must match attendance records")
        return self


class SessionResponse(BaseModel):
    id: str
    classId: str
    subject: str
    lecture: str
    date: str
    startTime: str
    scheduleKey: str | None = None
    present: int
    late: int
    absent: int
    excused: int
    records: list[SessionRecord] = Field(default_factory=list)


class MigrationRequest(BaseModel):
    students: list[dict] = Field(default_factory=list)
    classes: list[dict] = Field(default_factory=list)
    sessions: list[dict] = Field(default_factory=list)
