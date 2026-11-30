import unittest

from pydantic import ValidationError

from app.schemas.attendance import SessionCreate


class AttendanceSchemaTests(unittest.TestCase):
    def test_session_records_must_match_summary_totals(self) -> None:
        with self.assertRaises(ValidationError):
            SessionCreate(
                classId="class-1",
                subject="Mathematics",
                lecture="Lecture 1",
                date="2026-11-29",
                startTime="09:00",
                present=2,
                late=0,
                absent=0,
                excused=0,
                records=[{"studentId": "student-1", "status": "present"}],
            )

    def test_session_rejects_duplicate_student_records(self) -> None:
        with self.assertRaises(ValidationError):
            SessionCreate(
                classId="class-1",
                subject="Mathematics",
                lecture="Lecture 1",
                date="2026-11-29",
                startTime="09:00",
                present=2,
                late=0,
                absent=0,
                excused=0,
                records=[
                    {"studentId": "student-1", "status": "present"},
                    {"studentId": "student-1", "status": "present"},
                ],
            )


if __name__ == "__main__":
    unittest.main()
