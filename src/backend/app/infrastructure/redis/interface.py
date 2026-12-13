from typing import Protocol


class HashWriter(Protocol):
    def put(self, key: str, field: str, value: str) -> None:
        """Replace one field, raising OSError if storage is unavailable."""
        ...
