"""Focused tests for face image validation and MongoDB template persistence."""

import asyncio
import base64
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import cv2
import numpy as np
from fastapi import HTTPException

from app.api.routes.faces import (
    delete_face,
    delete_my_biometric_data,
    register_face,
    router as faces_router,
)
from app.schemas.faces import FaceImageRequest, FaceRecognitionRequest
from app.services.face_recognition import FACE_SIZE, FaceInputError, FaceRecognitionService


class AsyncContext:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeSession(AsyncContext):
    async def start_transaction(self):
        return AsyncContext()


class FakeMongoClient:
    def start_session(self):
        return FakeSession()


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    async def to_list(self, length=None):
        return self.documents


class FaceRecognitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = FaceRecognitionService()

    def test_static_biometric_deletion_route_precedes_student_id_route(self) -> None:
        paths = [route.path for route in faces_router.routes]
        my_data_path = next(index for index, path in enumerate(paths) if path.endswith("/my-data"))
        student_path = next(index for index, path in enumerate(paths) if path.endswith("/{student_id}"))
        self.assertLess(my_data_path, student_path)

    def test_rejects_malformed_base64(self) -> None:
        with self.assertRaises(FaceInputError):
            self.service.decode_image("not-base64")

    def test_recognition_request_validates_settings_ranges(self) -> None:
        valid = FaceRecognitionRequest(
            image_data="image",
            class_id="class-1",
            active_session_id="active-session-1",
            similarity_threshold=0.35,
            min_face_size=80,
        )
        self.assertEqual(valid.similarity_threshold, 0.35)
        self.assertEqual(valid.min_face_size, 80)

        with self.assertRaises(Exception):
            FaceRecognitionRequest(image_data="image", similarity_threshold=0.29)
        with self.assertRaises(Exception):
            FaceRecognitionRequest(image_data="image", min_face_size=301)

    def test_recognition_applies_similarity_threshold_and_min_face_size(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        self.service.set_template("student-1", np.full(FACE_SIZE, 127, dtype=np.uint8))

        recognizer = SimpleNamespace(predict=Mock(return_value=(0, 50.0)))
        with patch.object(
            self.service,
            "_find_faces",
            return_value=(gray, [(20, 20, 120, 120), (180, 180, 30, 30)]),
        ), patch.object(self.service, "_recognizer", recognizer):
            strict = self.service.recognize(
                image,
                similarity_threshold=0.60,
                min_face_size=40,
            )
            self.assertEqual(len(strict), 1)
            self.assertIsNone(strict[0].student_id)

            permissive = self.service.recognize(
                image,
                similarity_threshold=0.35,
                min_face_size=40,
            )
            self.assertEqual(permissive[0].student_id, "student-1")

    def test_accepts_line_wrapped_base64(self) -> None:
        image = np.zeros((240, 320, 3), dtype=np.uint8)
        encoded, buffer = cv2.imencode(".jpg", image)
        self.assertTrue(encoded)
        base64_text = base64.b64encode(buffer.tobytes()).decode("ascii")
        line_wrapped = "\n".join(
            base64_text[index : index + 32]
            for index in range(0, len(base64_text), 32)
        )
        decoded = self.service.decode_image(line_wrapped)
        self.assertEqual(decoded.shape, image.shape)

    def test_registration_endpoint_returns_422_for_invalid_image(self) -> None:
        request = FaceImageRequest(student_id="student-1", image_data="not-base64", consent=True)
        students = SimpleNamespace(
            find_one=AsyncMock(return_value={"id": "student-1"}),
            update_one=AsyncMock(),
        )
        fake_mongo = SimpleNamespace(database={"students": students})
        with self.assertRaises(HTTPException) as raised:
            with patch("app.api.routes.faces.mongo", fake_mongo):
                asyncio.run(register_face(request, {"id": "owner-1"}))
        self.assertEqual(raised.exception.status_code, 422)

    def test_registration_is_unavailable_when_enrollment_is_disabled(self) -> None:
        request = FaceImageRequest(student_id="student-1", image_data="valid", consent=True)
        with patch("app.api.routes.faces.settings", SimpleNamespace(face_enrollment_enabled=False)):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(register_face(request, {"id": "owner-1"}))
        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("ENABLE_FACE_ENROLLMENT=true", raised.exception.detail)

    def test_face_enrollment_persists_template_and_consent(self) -> None:
        async def exercise():
            request = FaceImageRequest(student_id="student-1", image_data="valid", consent=True)
            students = SimpleNamespace(
                find_one=AsyncMock(return_value={"id": "student-1"}),
                update_one=AsyncMock(return_value=SimpleNamespace(matched_count=1)),
            )
            templates = SimpleNamespace(replace_one=AsyncMock())
            fake_mongo = SimpleNamespace(
                database={"students": students, "face_templates": templates},
                client=FakeMongoClient(),
            )
            face = np.full(FACE_SIZE, 127, dtype=np.uint8)
            fake_service = SimpleNamespace(
                decode_image=Mock(return_value=np.zeros((2, 2, 3))),
                extract_template=Mock(return_value=face),
                set_template=Mock(),
            )
            configured_settings = SimpleNamespace(
                face_enrollment_enabled=True,
                face_consent_version="2026-12-01",
            )
            with patch("app.api.routes.faces.mongo", fake_mongo), \
                 patch("app.api.routes.faces.face_recognition", fake_service), \
                 patch("app.api.routes.faces.settings", configured_settings):
                response = await register_face(request, {"id": "owner-1"})

            self.assertTrue(response.registered)
            saved_template = templates.replace_one.await_args.args[1]
            self.assertEqual(saved_template["_id"], "student-1")
            self.assertEqual(saved_template["owner_id"], "owner-1")
            self.assertEqual(saved_template["face"], face.tobytes())
            update = students.update_one.await_args.args[1]["$set"]
            self.assertEqual(update["faceConsentVersion"], "2026-12-01")
            self.assertTrue(update["faceConsentAt"])
            fake_service.set_template.assert_called_once_with("student-1", face)

        asyncio.run(exercise())

    def test_failed_template_write_does_not_update_matcher(self) -> None:
        async def exercise():
            request = FaceImageRequest(student_id="student-1", image_data="valid", consent=True)
            students = SimpleNamespace(
                find_one=AsyncMock(return_value={"id": "student-1"}),
                update_one=AsyncMock(),
            )
            templates = SimpleNamespace(
                replace_one=AsyncMock(side_effect=RuntimeError("database unavailable"))
            )
            fake_mongo = SimpleNamespace(
                database={"students": students, "face_templates": templates},
                client=FakeMongoClient(),
            )
            fake_service = SimpleNamespace(
                decode_image=Mock(return_value=np.zeros((2, 2, 3))),
                extract_template=Mock(return_value=np.full(FACE_SIZE, 127, dtype=np.uint8)),
                set_template=Mock(),
            )
            with patch("app.api.routes.faces.mongo", fake_mongo), \
                 patch("app.api.routes.faces.face_recognition", fake_service), \
                 patch("app.api.routes.faces.settings", SimpleNamespace(
                     face_enrollment_enabled=True,
                     face_consent_version="2026-12-01",
                 )):
                with self.assertRaisesRegex(RuntimeError, "database unavailable"):
                    await register_face(request, {"id": "owner-1"})

            students.update_one.assert_not_called()
            fake_service.set_template.assert_not_called()

        asyncio.run(exercise())

    def test_owner_deletion_removes_database_templates_and_clears_consent(self) -> None:
        async def exercise():
            owner_filter = {"owner_id": "owner-1"}
            students = SimpleNamespace(update_many=AsyncMock())
            templates = SimpleNamespace(
                find=Mock(return_value=FakeCursor([{"student_id": "student-1"}])),
                delete_many=AsyncMock(),
            )
            fake_mongo = SimpleNamespace(
                database={"students": students, "face_templates": templates},
                client=FakeMongoClient(),
            )
            fake_service = SimpleNamespace(delete=Mock())
            with patch("app.api.routes.faces.mongo", fake_mongo), \
                 patch("app.api.routes.faces.face_recognition", fake_service):
                await delete_my_biometric_data({"id": "owner-1"})

            templates.delete_many.assert_awaited_once_with(owner_filter, session=unittest.mock.ANY)
            update = students.update_many.await_args.args[1]
            self.assertFalse(update["$set"]["faceRegistered"])
            self.assertIn("faceConsentAt", update["$unset"])
            fake_service.delete.assert_called_once_with("student-1")

        asyncio.run(exercise())

    def test_single_face_deletion_removes_template_and_consent(self) -> None:
        async def exercise():
            students = SimpleNamespace(
                find_one=AsyncMock(return_value={"id": "student-1"}),
                update_one=AsyncMock(),
            )
            templates = SimpleNamespace(delete_one=AsyncMock())
            fake_mongo = SimpleNamespace(
                database={"students": students, "face_templates": templates},
                client=FakeMongoClient(),
            )
            fake_service = SimpleNamespace(delete=Mock())
            with patch("app.api.routes.faces.mongo", fake_mongo), \
                 patch("app.api.routes.faces.face_recognition", fake_service):
                await delete_face("student-1", {"id": "owner-1"})

            templates.delete_one.assert_awaited_once()
            update = students.update_one.await_args.args[1]
            self.assertFalse(update["$set"]["faceRegistered"])
            self.assertIn("faceConsentVersion", update["$unset"])
            fake_service.delete.assert_called_once_with("student-1")

        asyncio.run(exercise())

    def test_application_startup_loads_mongodb_templates_into_matcher(self) -> None:
        import app.main as main_module

        documents = [{
            "student_id": "student-1",
            "owner_id": "owner-1",
            "face": np.zeros(FACE_SIZE, dtype=np.uint8).tobytes(),
        }]
        students = SimpleNamespace(
            find=Mock(return_value=FakeCursor([
                {"id": "student-1"},
                {"id": "old-template-student"},
            ])),
            update_many=AsyncMock(),
        )
        collection = SimpleNamespace(
            create_index=AsyncMock(),
            find=Mock(return_value=FakeCursor(documents)),
        )
        fake_service = SimpleNamespace(load_templates=Mock())
        with patch(
            "app.main.mongo",
            SimpleNamespace(database={"face_templates": collection, "students": students}),
        ), patch("app.main.face_recognition", fake_service):
            asyncio.run(main_module._load_face_templates())

        self.assertEqual(collection.create_index.await_count, 2)
        fake_service.load_templates.assert_called_once_with(documents)
        students.update_many.assert_awaited_once_with(
            {"id": {"$in": ["old-template-student"]}, "faceRegistered": True},
            {"$set": {"faceRegistered": False}, "$unset": {
                "faceConsentAt": "",
                "faceConsentVersion": "",
            }},
        )

    def test_face_templates_are_not_mounted_as_static_content(self) -> None:
        from app.main import app
        from starlette.routing import Mount

        mounts = [route.path for route in app.routes if isinstance(route, Mount)]
        self.assertFalse(any("upload" in path or "face_template" in path for path in mounts))

    def test_rejects_data_that_is_not_an_image(self) -> None:
        with self.assertRaises(FaceInputError):
            self.service.decode_image("bm90IGFuIGltYWdl")

    def test_returns_no_matches_when_no_face_is_detected(self) -> None:
        image = np.zeros((240, 320, 3), dtype=np.uint8)
        self.assertEqual(self.service.recognize(image), [])

    def test_registration_requires_exactly_one_face(self) -> None:
        image = np.zeros((240, 320, 3), dtype=np.uint8)
        with self.assertRaises(FaceInputError):
            self.service.extract_template(image)

    def test_registered_face_can_be_matched_and_deleted(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        with patch.object(self.service, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            face = self.service.extract_template(image)
            self.service.set_template("student-1", face)
            self.assertEqual(self.service.recognize(image)[0].student_id, "student-1")
            self.service.delete("student-1")
            self.assertIsNone(self.service.recognize(image)[0].student_id)

    def test_templates_loaded_from_mongodb_restore_matcher_after_restart(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        with patch.object(self.service, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            face = self.service.extract_template(image)

        restored = FaceRecognitionService()
        restored.load_templates([{
            "student_id": "student-1",
            "owner_id": "owner-1",
            "face": face.tobytes(),
        }])
        with patch.object(restored, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.assertEqual(restored.recognize(image)[0].student_id, "student-1")

    def test_invalid_mongodb_template_fails_startup_load(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "invalid face template"):
            self.service.load_templates([{
                "student_id": "student-1",
                "owner_id": "owner-1",
                "face": b"invalid",
            }])


if __name__ == "__main__":
    unittest.main()
