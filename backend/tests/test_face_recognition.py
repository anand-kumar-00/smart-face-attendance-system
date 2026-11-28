"""Focused tests for face image validation and the no-face recognition path."""

import asyncio
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from fastapi import HTTPException

from app.api.routes.faces import register_face
from app.schemas.faces import FaceImageRequest
from app.services.face_recognition import FaceInputError, FaceRecognitionService


class FaceRecognitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = TemporaryDirectory()
        self.service = FaceRecognitionService(Path(self.storage.name))

    def tearDown(self) -> None:
        self.storage.cleanup()

    def test_rejects_malformed_base64(self) -> None:
        with self.assertRaises(FaceInputError):
            self.service.decode_image("not-base64")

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
        request = FaceImageRequest(student_id="student-1", image_data="not-base64")
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(register_face(request))
        self.assertEqual(raised.exception.status_code, 422)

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
