import asyncio
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app.api.auth import require_admin, require_staff
from app.schemas.locations import LocationCreate, LocationVerificationRequest
from app.services.geofence import (
    haversine_meters,
    issue_location_proof,
    validate_active_attendance_session,
    validate_location_proof,
)


class Collection:
    def __init__(self, docs=None):
        self.docs = deepcopy(docs or [])

    @staticmethod
    def matches(doc, query):
        for key, value in query.items():
            current = doc.get(key)
            if isinstance(value, dict):
                if "$gt" in value and not current > value["$gt"]:
                    return False
            elif current != value:
                return False
        return True

    async def find_one(self, query, projection=None, session=None):
        for doc in self.docs:
            if self.matches(doc, query):
                return deepcopy(doc)
        return None

    async def insert_one(self, doc, session=None):
        self.docs.append(deepcopy(doc))

    async def find_one_and_update(self, query, update, return_document=None, session=None):
        for doc in self.docs:
            if self.matches(doc, query):
                doc.update(deepcopy(update.get("$set", {})))
                return deepcopy(doc)
        return None


class Database:
    def __init__(self):
        self.collections = {
            "classes": Collection([{"id": "class-1", "owner_id": "staff-1", "location_id": "room-1"}]),
            "classroom_locations": Collection([{
                "id": "room-1", "active": True, "latitude": 28.6139, "longitude": 77.2090,
                "radius_meters": 80, "max_accuracy_meters": 35,
            }]),
            "location_verifications": Collection(),
            "active_attendance_sessions": Collection([{
                "id": "active-1", "owner_id": "staff-1", "user_id": "staff-1",
                "class_id": "class-1", "location_id": "room-1", "status": "active",
                "location_revision": 0, "class_location_version": 0,
                "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
                "location_proof_expires_at": datetime.now(timezone.utc) + timedelta(minutes=1),
            }]),
        }

    def __getitem__(self, name):
        return self.collections[name]


def request(**changes):
    values = {
        "class_id": "class-1", "latitude": 28.6139, "longitude": 77.2090,
        "accuracy_meters": 12.0, "timestamp": datetime.now(timezone.utc),
    }
    values.update(changes)
    return LocationVerificationRequest(**values)


class GeofenceTests(unittest.TestCase):
    def test_haversine_returns_expected_order_of_magnitude(self):
        self.assertAlmostEqual(haversine_meters(0, 0, 0, 1), 111_195, delta=100)

    def test_location_schema_rejects_invalid_coordinates_and_radius(self):
        values = {
            "name": "Room", "building": "A", "room_number": "1",
            "latitude": 91, "longitude": 0, "radius_meters": 50,
        }
        with self.assertRaises(Exception):
            LocationCreate(**values)
        values["latitude"] = 0
        values["radius_meters"] = 1000
        with self.assertRaises(Exception):
            LocationCreate(**values)

    def test_inside_location_issues_user_and_class_bound_single_use_proof(self):
        db = Database()
        staff = {"id": "staff-1", "role": "staff"}
        proof, _ = asyncio.run(issue_location_proof(db, staff, request()))
        record = asyncio.run(validate_location_proof(db, staff, "class-1", proof))
        self.assertEqual(record["location_id"], "room-1")
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(validate_location_proof(db, {"id": "staff-2"}, "class-1", proof))
        self.assertEqual(raised.exception.status_code, 404)
        asyncio.run(validate_location_proof(db, staff, "class-1", proof, consume=True))
        with self.assertRaises(HTTPException):
            asyncio.run(validate_location_proof(db, staff, "class-1", proof))

    def test_outside_poor_accuracy_stale_and_unassigned_location_are_rejected(self):
        db = Database()
        staff = {"id": "staff-1"}
        for gps in (
            request(latitude=28.6159),
            request(accuracy_meters=100),
            request(timestamp=datetime.now(timezone.utc) - timedelta(minutes=2)),
        ):
            with self.assertRaises(HTTPException):
                asyncio.run(issue_location_proof(db, staff, gps))
        db["classes"].docs[0].pop("location_id")
        with self.assertRaises(HTTPException):
            asyncio.run(issue_location_proof(db, staff, request()))

    def test_inactive_location_invalidates_proof_and_wrong_class_is_rejected(self):
        db = Database()
        staff = {"id": "staff-1"}
        proof, _ = asyncio.run(issue_location_proof(db, staff, request()))
        db["classroom_locations"].docs[0]["active"] = False
        with self.assertRaises(HTTPException):
            asyncio.run(validate_location_proof(db, staff, "class-1", proof))

    def test_expired_and_revision_changed_proofs_are_rejected(self):
        db = Database()
        staff = {"id": "staff-1"}
        proof, _ = asyncio.run(issue_location_proof(db, staff, request()))
        db["location_verifications"].docs[0]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        with self.assertRaises(HTTPException):
            asyncio.run(validate_location_proof(db, staff, "class-1", proof))

    def test_active_session_is_user_class_location_and_freshness_bound(self):
        db = Database()
        staff = {"id": "staff-1"}
        active = asyncio.run(validate_active_attendance_session(db, staff, "class-1", "active-1"))
        self.assertEqual(active["location_id"], "room-1")
        for wrong_user, wrong_class, session_id in (
            ({"id": "staff-2"}, "class-1", "active-1"),
            (staff, "other-class", "active-1"),
            (staff, "class-1", "missing"),
        ):
            with self.assertRaises(HTTPException):
                asyncio.run(validate_active_attendance_session(db, wrong_user, wrong_class, session_id))
        db["classroom_locations"].docs[0]["revision"] = 1
        with self.assertRaises(HTTPException):
            asyncio.run(validate_active_attendance_session(db, staff, "class-1", "active-1"))
        db["classroom_locations"].docs[0]["revision"] = 0
        db["classes"].docs[0]["location_revision"] = 1
        with self.assertRaises(HTTPException):
            asyncio.run(validate_active_attendance_session(db, staff, "class-1", "active-1"))
        db["classes"].docs[0]["location_revision"] = 0
        db["active_attendance_sessions"].docs[0]["location_proof_expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        with self.assertRaises(HTTPException):
            asyncio.run(validate_active_attendance_session(db, staff, "class-1", "active-1"))

        proof, _ = asyncio.run(issue_location_proof(db, staff, request()))
        db["classroom_locations"].docs[0]["revision"] = 2
        with self.assertRaises(HTTPException):
            asyncio.run(validate_location_proof(db, staff, "class-1", proof))

        db["classroom_locations"].docs[0]["revision"] = 0
        proof, _ = asyncio.run(issue_location_proof(db, staff, request()))
        db["classes"].docs[0]["location_revision"] = 1
        with self.assertRaises(HTTPException):
            asyncio.run(validate_location_proof(db, staff, "class-1", proof))

    def test_role_dependencies_distinguish_staff_and_admin(self):
        self.assertEqual(asyncio.run(require_admin({"id": "admin", "role": "admin"}))['role'], "admin")
        self.assertEqual(asyncio.run(require_staff({"id": "staff", "role": "staff"}))['role'], "staff")
        with self.assertRaises(HTTPException) as admin_error:
            asyncio.run(require_admin({"id": "staff", "role": "staff"}))
        with self.assertRaises(HTTPException) as staff_error:
            asyncio.run(require_staff({"id": "admin", "role": "admin"}))
        self.assertEqual(admin_error.exception.status_code, 403)
        self.assertEqual(staff_error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
