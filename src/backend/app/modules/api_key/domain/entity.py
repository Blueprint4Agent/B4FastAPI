from dataclasses import dataclass, field
from datetime import datetime

from .key_generator import APIKeyGenerator
from .key_hasher import APIKeyHasher
from .name import APIKeyName
from .policy import APIKeyPolicy


@dataclass(frozen=True, slots=True)
class NewAPIKey:
    user_id: int
    name: APIKeyName
    key_prefix: str
    key_hash: str = field(repr=False)
    expires_at: datetime | None

    @classmethod
    def issue(
        cls,
        user_id: int,
        name: str,
        expires_at: datetime | None,
        generator: APIKeyGenerator,
        hasher: APIKeyHasher,
    ) -> tuple[str, "NewAPIKey"]:
        key_name = APIKeyName(name)
        raw = APIKeyPolicy.PREFIX + generator.generate(APIKeyPolicy.SECRET_BYTES)
        return raw, cls(
            user_id,
            key_name,
            raw[: APIKeyPolicy.VISIBLE_LENGTH],
            hasher.digest(raw),
            expires_at,
        )


@dataclass(frozen=True, slots=True)
class APIKey:
    id: int
    name: str
    key_prefix: str
    created_at: datetime
    request_count: int
    last_used_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None
