"""Face registration and matching with MongoDB-persisted normalized face crops."""

import base64
import binascii
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import cv2
import numpy as np

MAX_IMAGE_BYTES = 4 * 1024 * 1024
MIN_SIMILARITY_THRESHOLD = 0.3
MAX_SIMILARITY_THRESHOLD = 0.8
MIN_FACE_SIZE = 40
MAX_FACE_SIZE = 300
FACE_SIZE = (200, 200)


class FaceInputError(ValueError):
    """Raised when an image cannot be used for face registration or matching."""


@dataclass(frozen=True)
class FaceMatch:
    student_id: str | None
    confidence: float
    box: tuple[int, int, int, int]


class FaceRecognitionService:
    """Keeps normalized crops in memory while MongoDB provides durable storage."""

    def __init__(self) -> None:
        self._faces_by_student: dict[str, np.ndarray] = {}
        self._labels_by_student: dict[str, int] = {}
        self._student_by_label: dict[int, str] = {}
        self._next_label = 0
        self._recognizer = cv2.face.LBPHFaceRecognizer_create()
        self._detector = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        if self._detector.empty():
            raise RuntimeError("OpenCV's frontal-face detector could not be loaded")

    def load_templates(self, templates: Iterable[Mapping[str, object]]) -> None:
        self._faces_by_student.clear()
        self._labels_by_student.clear()
        self._student_by_label.clear()
        self._next_label = 0

        for template in sorted(templates, key=lambda item: str(item.get("student_id", ""))):
            student_id = template.get("student_id")
            owner_id = template.get("owner_id")
            stored_face = template.get("face")
            if (
                not isinstance(student_id, str)
                or not student_id
                or not isinstance(owner_id, str)
                or not owner_id
                or not isinstance(stored_face, (bytes, bytearray, memoryview))
                or len(stored_face) != FACE_SIZE[0] * FACE_SIZE[1]
            ):
                raise RuntimeError("MongoDB contains an invalid face template")

            face = np.frombuffer(stored_face, dtype=np.uint8).reshape(FACE_SIZE).copy()
            label = self._next_label
            self._next_label += 1
            self._faces_by_student[student_id] = face.copy()
            self._labels_by_student[student_id] = label
            self._student_by_label[label] = student_id

        self._train()

    def _train(self) -> None:
        if not self._faces_by_student:
            self._recognizer.clear()
            return
        faces: list[np.ndarray] = []
        labels: list[int] = []
        for student_id, label in self._labels_by_student.items():
            face = self._faces_by_student.get(student_id)
            if face is not None:
                faces.append(face)
                labels.append(label)
        self._recognizer.train(faces, np.asarray(labels, dtype=np.int32))

    @staticmethod
    def decode_image(image_data: str) -> np.ndarray:
        encoded = image_data.partition(",")[2] if image_data.startswith("data:") else image_data
        try:
            compact_encoded = "".join(encoded.split())
            image_bytes = base64.b64decode(compact_encoded, validate=True)
        except (binascii.Error, ValueError) as error:
            raise FaceInputError("The image must be valid base64 data") from error

        if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
            raise FaceInputError("The image must be smaller than 4 MB")

        image = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise FaceInputError("The uploaded data is not a supported image")
        return image

    def _find_faces(self, image: np.ndarray) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        boxes = self._detector.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(40, 40),
        )
        return gray, [tuple(int(value) for value in box) for box in boxes]

    @staticmethod
    def _normalise_face(gray: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
        x, y, width, height = box
        crop = gray[y : y + height, x : x + width]
        return cv2.resize(crop, FACE_SIZE, interpolation=cv2.INTER_AREA)

    def extract_template(self, image: np.ndarray) -> np.ndarray:
        gray, boxes = self._find_faces(image)
        if len(boxes) != 1:
            raise FaceInputError("Capture must contain exactly one clearly visible face")

        return self._normalise_face(gray, boxes[0])

    def set_template(self, student_id: str, face: np.ndarray) -> None:
        if not student_id or face.shape != FACE_SIZE or face.dtype != np.uint8:
            raise ValueError("Invalid normalized face template")
        if student_id not in self._labels_by_student:
            label = self._next_label
            self._next_label += 1
            self._labels_by_student[student_id] = label
            self._student_by_label[label] = student_id

        self._faces_by_student[student_id] = face.copy()
        self._train()

    def recognize(
        self,
        image: np.ndarray,
        similarity_threshold: float = 0.35,
        min_face_size: int = 80,
    ) -> list[FaceMatch]:
        if not MIN_SIMILARITY_THRESHOLD <= similarity_threshold <= MAX_SIMILARITY_THRESHOLD:
            raise ValueError("similarity_threshold must be between 0.3 and 0.8")
        if not MIN_FACE_SIZE <= min_face_size <= MAX_FACE_SIZE:
            raise ValueError("min_face_size must be between 40 and 300")

        gray, boxes = self._find_faces(image)
        matches = []
        for box in boxes:
            x, y, width, height = box
            if width < min_face_size or height < min_face_size:
                continue
            student_id = None
            confidence = 0.0
            if self._faces_by_student:
                label, distance = self._recognizer.predict(self._normalise_face(gray, box))
                confidence = max(0.0, min(1.0, 1 - float(distance) / 100))
                if confidence >= similarity_threshold:
                    student_id = self._student_by_label.get(label)
            matches.append(FaceMatch(student_id, confidence, box))
        return matches

    def delete(self, student_id: str) -> None:
        label = self._labels_by_student.pop(student_id, None)
        self._faces_by_student.pop(student_id, None)
        if label is not None:
            self._student_by_label.pop(label, None)
            self._train()


face_recognition = FaceRecognitionService()
