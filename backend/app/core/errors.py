from typing import Any


class DuplicateKeyError(Exception):
    """Raised when an in-memory unique index rejects a duplicate document."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}
