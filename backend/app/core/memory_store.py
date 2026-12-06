"""Small process-local document store for the application's async Mongo-style calls."""

from copy import deepcopy
from dataclasses import dataclass
from secrets import token_hex
from threading import RLock
from typing import Any

from app.core.errors import DuplicateKeyError

Document = dict[str, Any]
_MISSING = object()


@dataclass(frozen=True)
class _Index:
    fields: tuple[str, ...]
    unique: bool
    sparse: bool


@dataclass(frozen=True)
class InsertOneResult:
    inserted_id: Any


@dataclass(frozen=True)
class UpdateResult:
    matched_count: int
    modified_count: int
    upserted_id: Any = None


@dataclass(frozen=True)
class DeleteResult:
    deleted_count: int


def _get_path(document: Document, path: str) -> Any:
    value: Any = document
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return _MISSING
        value = value[part]
    return value


def _set_path(document: Document, path: str, value: Any) -> None:
    target = document
    parts = path.split(".")
    for part in parts[:-1]:
        child = target.get(part)
        if not isinstance(child, dict):
            child = {}
            target[part] = child
        target = child
    target[parts[-1]] = deepcopy(value)


def _unset_path(document: Document, path: str) -> None:
    target = document
    parts = path.split(".")
    for part in parts[:-1]:
        child = target.get(part)
        if not isinstance(child, dict):
            return
        target = child
    target.pop(parts[-1], None)


def _matches(document: Document, query: Document) -> bool:
    for field, expected in query.items():
        actual = _get_path(document, field)
        if isinstance(expected, dict):
            if "$in" in expected:
                if actual is _MISSING or actual not in expected["$in"]:
                    return False
            elif "$exists" in expected:
                if (actual is not _MISSING) != bool(expected["$exists"]):
                    return False
            else:
                return False
        elif actual is _MISSING:
            if expected is not None:
                return False
        elif actual != expected:
            return False
    return True


def _project(document: Document, projection: Document | None) -> Document:
    result = deepcopy(document)
    if not projection:
        return result
    included = [key for key, enabled in projection.items() if enabled and key != "_id"]
    include_mode = bool(included) or (
        bool(projection.get("_id"))
        and not any(not enabled for enabled in projection.values())
    )
    if include_mode:
        projected: Document = {}
        for key in included:
            value = _get_path(result, key)
            if value is not _MISSING:
                _set_path(projected, key, value)
        if projection.get("_id", 1) and "_id" in result:
            projected.setdefault("_id", deepcopy(result["_id"]))
        return projected
    for key, enabled in projection.items():
        if not enabled:
            _unset_path(result, key)
    return result


def _apply_update(document: Document, update: Document, inserting: bool = False) -> Document:
    result = deepcopy(document)
    if not any(key.startswith("$") for key in update):
        return deepcopy(update)
    for key, values in update.items():
        if key == "$set" or (key == "$setOnInsert" and inserting):
            for field, value in values.items():
                _set_path(result, field, value)
        elif key == "$unset":
            for field in values:
                _unset_path(result, field)
        elif key != "$setOnInsert":
            raise ValueError(f"Unsupported in-memory update operator: {key}")
    return result


class MemoryCursor:
    def __init__(self, documents: list[Document]) -> None:
        self._documents = documents

    def sort(self, key_or_list: str | list[tuple[str, int]], direction: int = 1) -> "MemoryCursor":
        fields = [(key_or_list, direction)] if isinstance(key_or_list, str) else key_or_list
        for field, order in reversed(fields):
            self._documents.sort(
                key=lambda document: (
                    (value := _get_path(document, field)) is _MISSING,
                    None if value is _MISSING else value,
                ),
                reverse=order < 0,
            )
        return self

    async def to_list(self, length: int | None = None) -> list[Document]:
        documents = self._documents if length is None else self._documents[:length]
        return deepcopy(documents)


class MemoryCollection:
    def __init__(self, name: str, lock: RLock) -> None:
        self.name = name
        self._lock = lock
        self._documents: list[Document] = []
        self._indexes = [_Index(("_id",), unique=True, sparse=False)]

    async def create_index(
        self,
        keys: str | list[tuple[str, int]],
        unique: bool = False,
        sparse: bool = False,
        **_: Any,
    ) -> str:
        fields = (keys,) if isinstance(keys, str) else tuple(field for field, _ in keys)
        index = _Index(fields, unique, sparse)
        with self._lock:
            if unique:
                for position, document in enumerate(self._documents):
                    self._check_unique(document, index, excluded_position=position)
            if index not in self._indexes:
                self._indexes.append(index)
        return "_".join(f"{field}_1" for field in fields)

    async def insert_one(self, document: Document) -> InsertOneResult:
        candidate = deepcopy(document)
        candidate.setdefault("_id", token_hex(12))
        with self._lock:
            self._check_all_unique(candidate)
            self._documents.append(candidate)
        return InsertOneResult(candidate["_id"])

    async def find_one(
        self,
        query: Document | None = None,
        projection: Document | None = None,
    ) -> Document | None:
        query = query or {}
        with self._lock:
            for document in self._documents:
                if _matches(document, query):
                    return _project(document, projection)
        return None

    def find(self, query: Document | None = None, projection: Document | None = None) -> MemoryCursor:
        query = query or {}
        with self._lock:
            documents = [
                _project(document, projection)
                for document in self._documents
                if _matches(document, query)
            ]
        return MemoryCursor(documents)

    async def update_one(
        self,
        query: Document,
        update: Document,
        upsert: bool = False,
    ) -> UpdateResult:
        with self._lock:
            for position, document in enumerate(self._documents):
                if not _matches(document, query):
                    continue
                candidate = _apply_update(document, update)
                self._check_all_unique(candidate, excluded_position=position)
                modified = int(candidate != document)
                self._documents[position] = candidate
                return UpdateResult(1, modified)

            if not upsert:
                return UpdateResult(0, 0)
            base = {
                key: deepcopy(value)
                for key, value in query.items()
                if not isinstance(value, dict)
            }
            base.setdefault("_id", token_hex(12))
            candidate = _apply_update(base, update, inserting=True)
            self._check_all_unique(candidate)
            self._documents.append(candidate)
            return UpdateResult(0, 0, candidate["_id"])

    async def update_many(self, query: Document, update: Document) -> UpdateResult:
        matched = 0
        modified = 0
        with self._lock:
            for position, document in enumerate(self._documents):
                if not _matches(document, query):
                    continue
                candidate = _apply_update(document, update)
                self._check_all_unique(candidate, excluded_position=position)
                matched += 1
                modified += int(candidate != document)
                self._documents[position] = candidate
        return UpdateResult(matched, modified)

    async def delete_one(self, query: Document) -> DeleteResult:
        with self._lock:
            for position, document in enumerate(self._documents):
                if _matches(document, query):
                    del self._documents[position]
                    return DeleteResult(1)
        return DeleteResult(0)

    def _check_all_unique(self, candidate: Document, excluded_position: int | None = None) -> None:
        for index in self._indexes:
            if index.unique:
                self._check_unique(candidate, index, excluded_position)

    def _check_unique(
        self,
        candidate: Document,
        index: _Index,
        excluded_position: int | None = None,
    ) -> None:
        if index.sparse and all(_get_path(candidate, field) is _MISSING for field in index.fields):
            return
        candidate_key = tuple(_get_path(candidate, field) for field in index.fields)
        for position, existing in enumerate(self._documents):
            if position == excluded_position:
                continue
            if index.sparse and all(_get_path(existing, field) is _MISSING for field in index.fields):
                continue
            existing_key = tuple(_get_path(existing, field) for field in index.fields)
            if candidate_key == existing_key:
                fields = ", ".join(index.fields)
                raise DuplicateKeyError(
                    f"Duplicate value for unique in-memory index on {fields}",
                    {"keyPattern": {field: 1 for field in index.fields}},
                )


class MemoryDatabase:
    def __init__(self) -> None:
        self._lock = RLock()
        self._collections: dict[str, MemoryCollection] = {}

    def __getitem__(self, name: str) -> MemoryCollection:
        with self._lock:
            if name not in self._collections:
                self._collections[name] = MemoryCollection(name, self._lock)
            return self._collections[name]
