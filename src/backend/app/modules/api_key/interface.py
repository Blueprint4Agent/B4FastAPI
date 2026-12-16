from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class APIKeyInfo:
    id: int
    name: str
    key_prefix: str
    created_at: datetime
    request_count: int
    last_used_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None


class APIKeyModule(Protocol):
    async def authenticate(self, raw: str) -> int: ...
    async def create(
        self, user_id: int, name: str, expires_at: datetime | None
    ) -> tuple[str, APIKeyInfo]: ...
    async def list_keys(self, user_id: int) -> tuple[APIKeyInfo, ...]: ...
    async def set_enabled(self, user_id: int, key_id: int, enabled: bool) -> APIKeyInfo: ...
    async def delete(self, user_id: int, key_id: int) -> APIKeyInfo: ...

    async def publish_created(self, user_id: int, key: APIKeyInfo) -> None: ...

    async def publish_status_updated(self, user_id: int, key: APIKeyInfo) -> None: ...

    async def publish_deleted(self, user_id: int, key: APIKeyInfo) -> None: ...
