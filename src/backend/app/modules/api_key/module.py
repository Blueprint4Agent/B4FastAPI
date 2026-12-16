from datetime import UTC, datetime

from .domain.entity import APIKey, NewAPIKey
from .domain.events import APIKeyRealtimeEventType, KeyPublisher
from .domain.key_generator import APIKeyGenerator
from .domain.key_hasher import APIKeyHasher
from .domain.policy import APIKeyPolicy
from .exceptions import InvalidAPIKey, KeyNotFound
from .interface import APIKeyInfo, APIKeyModule
from .repository import APIKeyRepository


def _info(key: APIKey | None) -> APIKeyInfo:
    if key is None:
        raise KeyNotFound()
    return APIKeyInfo(
        key.id,
        key.name,
        key.key_prefix,
        key.created_at,
        key.request_count,
        key.last_used_at,
        key.expires_at,
        key.revoked_at,
    )


class APIKeyModuleImpl(APIKeyModule):
    def __init__(
        self,
        repository: APIKeyRepository,
        generator: APIKeyGenerator,
        hasher: APIKeyHasher,
        publisher: KeyPublisher,
    ):
        self._repository = repository
        self._generator = generator
        self._hasher = hasher
        self._publisher = publisher

    async def authenticate(self, raw: str) -> int:
        digest = self._hasher.digest(APIKeyPolicy.normalize(raw))
        owner = await self._repository.record_use(digest, datetime.now(UTC))
        if owner is None:
            raise InvalidAPIKey()
        return owner

    async def create(
        self, user_id: int, name: str, expires_at: datetime | None
    ) -> tuple[str, APIKeyInfo]:
        raw, key = NewAPIKey.issue(user_id, name, expires_at, self._generator, self._hasher)
        return raw, _info(await self._repository.add(key))

    async def list_keys(self, user_id: int) -> tuple[APIKeyInfo, ...]:
        return tuple(_info(key) for key in await self._repository.list_keys(user_id))

    async def set_enabled(self, user_id: int, key_id: int, enabled: bool) -> APIKeyInfo:
        return _info(
            await self._repository.set_enabled(user_id, key_id, enabled, datetime.now(UTC))
        )

    async def delete(self, user_id: int, key_id: int) -> APIKeyInfo:
        return _info(await self._repository.delete(user_id, key_id))

    async def publish_created(self, user_id: int, key: APIKeyInfo) -> None:
        await self._publisher(user_id, APIKeyRealtimeEventType.CREATED, key)

    async def publish_status_updated(self, user_id: int, key: APIKeyInfo) -> None:
        await self._publisher(user_id, APIKeyRealtimeEventType.STATUS_UPDATED, key)

    async def publish_deleted(self, user_id: int, key: APIKeyInfo) -> None:
        await self._publisher(user_id, APIKeyRealtimeEventType.DELETED, key)
