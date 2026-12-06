"""Focused tests for face image validation and the no-face recognition path."""

import asyncio
import base64
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import cv2
import numpy as np
from fastapi import HTTPException

from app.api.routes.faces import delete_my_biometric_data, register_face, router as faces_router
from app.schemas.faces import FaceImageRequest
from app.services.face_recognition import FaceInputError, FaceRecognitionService


class FaceRecognitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = TemporaryDirectory()
        self.service = FaceRecognitionService(Path(self.storage.name))

    def tearDown(self) -> None:
        self.storage.cleanup()

    def test_static_biometric_deletion_route_precedes_student_id_route(self) -> None:
        paths = [route.path for route in faces_router.routes]
        my_data_path = next(index for index, path in enumerate(paths) if path.endswith("/my-data"))
        student_path = next(index for index, path in enumerate(paths) if path.endswith("/{student_id}"))
        self.assertLess(my_data_path, student_path)

    def test_rejects_malformed_base64(self) -> None:
        with self.assertRaises(FaceInputError):
            self.service.decode_image("not-base64")

    @unittest.skipIf(os.name == "nt", "Windows uses ACLs rather than POSIX mode bits")
    def test_template_directory_has_private_mode(self) -> None:
        mode = stat.S_IMODE(Path(self.storage.name).stat().st_mode)
        self.assertEqual(mode, 0o700)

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
        collection = SimpleNamespace(find_one=AsyncMock(return_value={"id": "student-1"}))
        database = {"students": collection}
        fake_mongo = SimpleNamespace(database=database)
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

    def test_face_enrollment_records_consent_timestamp_and_version(self) -> None:
        request = FaceImageRequest(student_id="student-1", image_data="valid", consent=True)
        collection = SimpleNamespace(find_one=AsyncMock(return_value={"id": "student-1"}),
                                     update_one=AsyncMock())
        fake_mongo = SimpleNamespace(database={"students": collection})
        fake_service = SimpleNamespace(decode_image=Mock(return_value=np.zeros((2, 2, 3))), register=Mock())
        with patch("app.api.routes.faces.mongo", fake_mongo), \
             patch("app.api.routes.faces.face_recognition", fake_service):
            response = asyncio.run(register_face(request, {"id": "owner-1"}))
        self.assertTrue(response.registered)
        change = collection.update_one.await_args.args[1]["$set"]
        self.assertEqual(change["faceConsentVersion"], "2026-12-01")
        self.assertTrue(change["faceConsentAt"])

    def test_owner_deletion_removes_face_files_and_clears_student_consent(self) -> None:
        cursor = SimpleNamespace(to_list=AsyncMock(return_value=[{"id": "student-1"}]))
        collection = SimpleNamespace(find=Mock(return_value=cursor), update_many=AsyncMock())
        fake_mongo = SimpleNamespace(database={"students": collection})
        fake_service = SimpleNamespace(delete=Mock())
        with patch("app.api.routes.faces.mongo", fake_mongo), \
             patch("app.api.routes.faces.face_recognition", fake_service):
            asyncio.run(delete_my_biometric_data({"id": "owner-1"}))
        fake_service.delete.assert_called_once_with("student-1")
        update = collection.update_many.await_args.args[1]
        self.assertFalse(update["$set"]["faceRegistered"])
        self.assertIn("faceConsentAt", update["$unset"])

    def test_face_template_directory_is_not_mounted_as_static_content(self) -> None:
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
            self.service.register("student-1", image)

    def test_registered_face_can_be_matched_and_deleted(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        with patch.object(self.service, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.service.register("student-1", image)
            self.assertEqual(self.service.recognize(image)[0].student_id, "student-1")
            self.service.delete("student-1")
            self.assertIsNone(self.service.recognize(image)[0].student_id)

    def test_registered_face_is_restored_after_service_restart(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        with patch.object(self.service, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.service.register("student-1", image)

        restored = FaceRecognitionService(Path(self.storage.name))
        with patch.object(restored, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.assertEqual(restored.recognize(image)[0].student_id, "student-1")

    def test_deleting_face_removes_persisted_template(self) -> None:
        image = np.full((240, 320, 3), 127, dtype=np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        with patch.object(self.service, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.service.register("student-1", image)
        self.service.delete("student-1")

        restored = FaceRecognitionService(Path(self.storage.name))
        with patch.object(restored, "_find_faces", return_value=(gray, [(20, 20, 160, 160)])):
            self.assertIsNone(restored.recognize(image)[0].student_id)


if __name__ == "__main__":
    unittest.main()
