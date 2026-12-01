"""Face registration and matching with locally persisted, normalised face crops."""

import base64
import binascii
import hashlib
import os
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from app.core.config import settings

MAX_IMAGE_BYTES = 4 * 1024 * 1024
MATCH_DISTANCE_LIMIT = 65.0
FACE_SIZE = (200, 200)
DEFAULT_TEMPLATE_DIR = settings.resolved_face_template_dir


class FaceInputError(ValueError):
    """Raised when an image cannot be used for face registration or matching."""


@dataclass(frozen=True)
class FaceMatch:
    student_id: str | None
    confidence: float
    box: tuple[int, int, int, int]


class FaceRecognitionService:
    """Stores normalised face crops locally and rebuilds its LBPH model on startup."""

    def __init__(self, storage_dir: Path = DEFAULT_TEMPLATE_DIR) -> None:
        self._storage_dir = storage_dir
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        try:
            self._storage_dir.chmod(0o700)
        except OSError:
            # Windows ACLs do not map POSIX modes; deployment must restrict access there.
            pass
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
        self._load_templates()

    @staticmethod
    def _template_name(student_id: str) -> str:
        return hashlib.sha256(student_id.encode("utf-8")).hexdigest() + ".npz"

    def _load_templates(self) -> None:
        for path in sorted(self._storage_dir.glob("*.npz")):
            try:
                with np.load(path, allow_pickle=False) as template:
                    student_id = str(template["student_id"].item())
                    face = template["face"]
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
                raise RuntimeError(f"Could not load face template '{path}'") from error

            if (
                path.name != self._template_name(student_id)
                or face.shape != FACE_SIZE
                or face.dtype != np.uint8
                or not student_id
            ):
                raise RuntimeError(f"Face template '{path}' has invalid data")

            label = self._next_label
            self._next_label += 1
            self._faces_by_student[student_id] = face.copy()
            self._labels_by_student[student_id] = label
            self._student_by_label[label] = student_id

        self._train()

    def _save_template(self, student_id: str, face: np.ndarray) -> None:
        destination = self._storage_dir / self._template_name(student_id)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(dir=self._storage_dir, suffix=".tmp", delete=False) as file:
                temporary_path = Path(file.name)
                np.savez_compressed(file, student_id=np.asarray(student_id), face=face)
            os.replace(temporary_path, destination)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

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

    def register(self, student_id: str, image: np.ndarray) -> None:
        gray, boxes = self._find_faces(image)
        if len(boxes) != 1:
            raise FaceInputError("Capture must contain exactly one clearly visible face")

        face = self._normalise_face(gray, boxes[0])
        self._save_template(student_id, face)

        if student_id not in self._labels_by_student:
            label = self._next_label
            self._next_label += 1
            self._labels_by_student[student_id] = label
            self._student_by_label[label] = student_id

        self._faces_by_student[student_id] = face
        self._train()

    def recognize(self, image: np.ndarray) -> list[FaceMatch]:
        gray, boxes = self._find_faces(image)
        matches = []
        for box in boxes:
            student_id = None
            confidence = 0.0
            if self._faces_by_student:
                label, distance = self._recognizer.predict(self._normalise_face(gray, box))
                confidence = max(0.0, min(1.0, 1 - float(distance) / 100))
                if distance <= MATCH_DISTANCE_LIMIT:
                    student_id = self._student_by_label.get(label)
            matches.append(FaceMatch(student_id, confidence, box))
        return matches

    def delete(self, student_id: str) -> None:
        template_path = self._storage_dir / self._template_name(student_id)
        if template_path.exists():
            template_path.unlink()

        label = self._labels_by_student.pop(student_id, None)
        self._faces_by_student.pop(student_id, None)
        if label is not None:
            self._student_by_label.pop(label, None)
            self._train()


face_recognition = FaceRecognitionService()
