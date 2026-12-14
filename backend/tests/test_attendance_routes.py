import asyncio
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes.attendance import (
    create_session,
    delete_class,
    delete_session,
    delete_student,
    migrate_local_storage,
    update_session,
    update_student,
)
from app.schemas.attendance import MigrationRequest, SessionCreate, SessionUpdate, StudentUpdate


OWNER = {"id": "owner-1"}
OWNER_FILTER = {"owner_id": OWNER["id"]}
CLASS = {"owner_id": OWNER["id"], "id": "class-1"}


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    async def to_list(self, length=None):
        return copy.deepcopy(self.documents if length is None else self.documents[:length])


def _matches(document, query):
    for key, expected in query.items():
        value = document
        for part in key.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        if isinstance(expected, dict) and "$in" in expected:
            if value not in expected["$in"]:
                return False
        elif key == "records.studentId":
            if not any(record.get("studentId") == expected for record in document.get("records", [])):
                return False
        elif value != expected:
            return False
    return True


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = copy.deepcopy(documents or [])
        self.fail_next_update = False
        self.summary_update_calls = 0
        self.fail_update_on_call = None

    async def find_one(self, query, projection=None, session=None):
        for document in self.documents:
            if _matches(document, query):
                return copy.deepcopy(document)
        return None

    def find(self, query, projection=None, session=None):
        found = [copy.deepcopy(document) for document in self.documents if _matches(document, query)]
        if projection:
            fields = [field for field, enabled in projection.items() if enabled]
            found = [{field: document[field] for field in fields if field in document} for document in found]
        return FakeCursor(found)

    async def insert_one(self, document, session=None):
        self.documents.append(copy.deepcopy(document))
        return SimpleNamespace(inserted_id=document["id"])

    async def update_one(self, query, update, session=None):
        is_summary_update = "attendance" in update.get("$set", {})
        if is_summary_update:
            self.summary_update_calls += 1
        if is_summary_update and self.fail_next_update:
            self.fail_next_update = False
            raise RuntimeError("simulated student summary write failure")
        if is_summary_update and self.summary_update_calls == self.fail_update_on_call:
            raise RuntimeError("simulated student summary write failure")
        for document in self.documents:
            if _matches(document, query):
                document.update(copy.deepcopy(update.get("$set", {})))
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    async def delete_one(self, query, session=None):
        for index, document in enumerate(self.documents):
            if _matches(document, query):
                del self.documents[index]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


class FakeTransaction:
    def __init__(self, database):
        self.database = database
        self.snapshot = None

    async def __aenter__(self):
        self.snapshot = {
            name: copy.deepcopy(collection.documents)
            for name, collection in self.database.collections.items()
        }
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        if exc_type is not None:
            for name, documents in self.snapshot.items():
                self.database.collections[name].documents = documents
        return False


class FakeSession:
    def __init__(self, database):
        self.database = database

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def start_transaction(self):
        return FakeTransaction(self.database)


class FakeDatabase:
    def __init__(self, collections):
        self.collections = collections

    def __getitem__(self, name):
        return self.collections[name]


class FakeClient:
    def __init__(self, database):
        self.database = database

    def start_session(self):
        return FakeSession(self.database)


def student(student_id):
    return {
        **OWNER_FILTER,
        "id": student_id,
        "studentCode": "STU-001",
        "name": "Student One",
        "email": "student1@example.org",
        "classId": CLASS["id"],
        "rollNumber": "1",
        "registeredOn": "2026-01-01",
        "attendance": {},
    }


def request(records, subject="Math", schedule_key=None):
    counts = {
        status: sum(record["status"] == status for record in records)
        for status in ("present", "late", "absent", "excused")
    }
    return SessionCreate(
        classId=CLASS["id"],
        subject=subject,
        lecture="Lecture 1",
        date="2026-12-01",
        startTime="09:00",
        scheduleKey=schedule_key,
        activeSessionId="active-session-1",
        **counts,
        records=records,
    )


class AttendanceSessionRouteTests(unittest.TestCase):
    def setUp(self):
        self.students = FakeCollection([student("student-1"), student("student-2")])
        self.sessions = FakeCollection()
        self.database = FakeDatabase({
            "classes": FakeCollection([CLASS, {"owner_id": OWNER["id"], "id": "class-2"}]),
            "students": self.students,
            "sessions": self.sessions,
            "active_attendance_sessions": FakeCollection([{
                "id": "active-session-1", "owner_id": OWNER["id"], "user_id": OWNER["id"],
                "class_id": CLASS["id"], "location_id": "location-1", "status": "active",
                "subject": "Math", "lecture": "Lecture 1", "date": "2026-12-01",
                "start_time": "09:00", "schedule_key": None,
            }]),
            "face_templates": FakeCollection([{
                "_id": "student-1",
                "student_id": "student-1",
                "owner_id": OWNER["id"],
                "face": b"template",
            }]),
        })
        self.mongo = SimpleNamespace(
            database=self.database,
            client=FakeClient(self.database),
        )
        self.patch = patch("app.api.routes.attendance.mongo", self.mongo)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.proof_patch = patch(
            "app.api.routes.attendance.validate_active_attendance_session",
            new=AsyncMock(return_value={
                "id": "active-session-1",
                "location_id": "location-1",
                "location_verified_at": "2026-12-01T09:00:00+00:00",
                "location_accuracy_band": "high",
                "subject": "Math", "lecture": "Lecture 1", "date": "2026-12-01",
                "start_time": "09:00", "schedule_key": None,
            }),
        )
        self.proof_patch.start()
        self.addCleanup(self.proof_patch.stop)

    def student_doc(self, student_id="student-1"):
        return next(item for item in self.students.documents if item["id"] == student_id)

    def create(self, records, subject="Math"):
        return asyncio.run(create_session(request(records, subject), OWNER))

    def test_create_session_builds_student_summary_from_records(self):
        created = self.create([
            {"studentId": "student-1", "status": "present"},
            {"studentId": "student-2", "status": "absent"},
        ])
        self.assertEqual(created.present, 1)
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 1, "attended": 1})
        self.assertEqual(self.student_doc("student-2")["attendance"]["Math"], {"conducted": 1, "attended": 0})

    def test_legacy_migration_cannot_bypass_verified_attendance_writes(self):
        for body in (
            MigrationRequest(sessions=[{"id": "forged-session"}]),
            MigrationRequest(students=[{"id": "student-x", "attendance": {"Math": {"conducted": 1, "attended": 1}}}]),
        ):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(migrate_local_storage(body, OWNER))
            self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(self.sessions.documents, [])

    def test_class_with_attendance_history_cannot_be_deleted(self):
        self.students.documents.clear()
        self.sessions.documents.append({**OWNER_FILTER, "id": "session-1", "classId": CLASS["id"]})
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(delete_class(CLASS["id"], OWNER))
        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn(CLASS["id"], [item["id"] for item in self.database["classes"].documents])

    def test_deleting_student_also_deletes_template_and_updates_matcher(self):
        with patch("app.api.routes.attendance.face_recognition") as recognizer:
            asyncio.run(delete_student("student-1", OWNER))

        self.assertEqual(self.students.documents, [student("student-2")])
        self.assertEqual(self.database["face_templates"].documents, [])
        recognizer.delete.assert_called_once_with("student-1")

    def test_edit_session_recalculates_affected_summaries(self):
        created = self.create([{"studentId": "student-1", "status": "present"}])
        updated = asyncio.run(update_session(
            created.id,
            SessionUpdate(present=0, late=0, absent=1, excused=0,
                          records=[{"studentId": "student-1", "status": "absent"}]),
            OWNER,
        ))
        self.assertEqual(updated.records[0].status, "absent")
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 1, "attended": 0})

    def test_edit_can_change_the_student_attendance_status(self):
        created = self.create([{"studentId": "student-1", "status": "absent"}])
        asyncio.run(update_session(
            created.id,
            SessionUpdate(present=0, late=1, absent=0, excused=0,
                          records=[{"studentId": "student-1", "status": "late"}]),
            OWNER,
        ))
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 1, "attended": 1})

    def test_edit_recalculates_both_removed_and_added_students(self):
        created = self.create([{"studentId": "student-1", "status": "present"}])
        asyncio.run(update_session(
            created.id,
            SessionUpdate(present=1, late=0, absent=0, excused=0,
                          records=[{"studentId": "student-2", "status": "present"}]),
            OWNER,
        ))
        self.assertEqual(self.student_doc("student-1")["attendance"], {})
        self.assertEqual(
            self.student_doc("student-2")["attendance"]["Math"],
            {"conducted": 1, "attended": 1},
        )

    def test_delete_session_reverses_its_summary_effect(self):
        created = self.create([{"studentId": "student-1", "status": "present"}])
        asyncio.run(delete_session(created.id, OWNER))
        self.assertEqual(self.student_doc()["attendance"], {})
        self.assertEqual(self.sessions.documents, [])

    def test_multiple_sessions_recalculate_without_removing_other_session_totals(self):
        first = self.create([{"studentId": "student-1", "status": "present"}])
        self.create([{"studentId": "student-1", "status": "late"}])
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 2, "attended": 2})
        asyncio.run(delete_session(first.id, OWNER))
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 1, "attended": 1})

    def test_session_changes_preserve_unattributed_legacy_summary_totals(self):
        self.student_doc()["attendance"] = {"Math": {"conducted": 4, "attended": 3}}
        created = self.create([{"studentId": "student-1", "status": "present"}])
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 5, "attended": 4})
        asyncio.run(delete_session(created.id, OWNER))
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 4, "attended": 3})

    def test_changing_student_class_resets_summary_and_legacy_baseline(self):
        created = self.create([{"studentId": "student-1", "status": "present"}])
        asyncio.run(update_student(
            "student-1",
            StudentUpdate(
                name="Student One",
                email="student1@example.org",
                classId="class-2",
                rollNumber="2",
            ),
            OWNER,
        ))
        self.assertEqual(self.student_doc()["attendance"], {})
        self.assertEqual(self.student_doc()["attendanceBaseline"], {})
        asyncio.run(delete_session(created.id, OWNER))
        self.assertEqual(self.student_doc()["attendance"], {})

    def test_invalid_student_reference_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            self.create([{"studentId": "unknown-student", "status": "present"}])
        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(self.sessions.documents, [])

    def test_duplicate_attendance_records_are_rejected(self):
        with self.assertRaises(ValidationError):
            request([
                {"studentId": "student-1", "status": "present"},
                {"studentId": "student-1", "status": "absent"},
            ])

    def test_legacy_duplicate_records_can_be_replaced_with_valid_records(self):
        self.sessions.documents.append({
            **OWNER_FILTER,
            "id": "legacy-session",
            "classId": CLASS["id"],
            "subject": "Math",
            "lecture": "Lecture 1",
            "date": "2026-12-01",
            "startTime": "09:00",
            "present": 2,
            "late": 0,
            "absent": 0,
            "excused": 0,
            "records": [
                {"studentId": "student-1", "status": "present"},
                {"studentId": "student-1", "status": "present"},
            ],
        })
        asyncio.run(update_session(
            "legacy-session",
            SessionUpdate(present=0, late=0, absent=1, excused=0,
                          records=[{"studentId": "student-1", "status": "absent"}]),
            OWNER,
        ))
        self.assertEqual(self.student_doc()["attendance"]["Math"], {"conducted": 1, "attended": 0})

    def test_failed_summary_write_rolls_back_session_and_student_updates(self):
        self.students.fail_update_on_call = 2
        with self.assertRaisesRegex(RuntimeError, "simulated student summary write failure"):
            self.create([
                {"studentId": "student-1", "status": "present"},
                {"studentId": "student-2", "status": "absent"},
            ])
        self.assertEqual(self.sessions.documents, [])
        self.assertEqual(self.student_doc()["attendance"], {})


if __name__ == "__main__":
    unittest.main()
