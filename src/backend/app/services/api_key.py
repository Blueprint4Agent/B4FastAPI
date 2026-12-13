from app.common.database import transactions
from app.core.config.settings import SETTINGS
from app.core.observability.service import observe_service
from app.core.realtime import APIKeyRealtimeEventType
from app.models.api_key import (
    APIKeyCreateForm,
    APIKeyCreateResponse,
    APIKeyResponse,
    APIKeysResponse,
    APIKeyStatusUpdateForm,
)
from app.models.user import UserResponse
from app.modules.api_key.exceptions import KeyCreationFailed
from app.modules.api_key.infrastructure.key_generator import SecureAPIKeyGenerator
from app.modules.api_key.infrastructure.key_hasher import HMACAPIKeyHasher
from app.modules.api_key.infrastructure.repository import SqlAPIKeyRepository
from app.modules.api_key.interface import APIKeyInfo, APIKeyModule
from app.modules.api_key.module import APIKeyModuleImpl
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.module import IdentityModuleImpl
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.module import UserModuleImpl
from app.services.realtime import RealtimeService
from app.usecases import (
    authenticate_api_key,
    create_api_key,
    delete_api_key,
    list_api_keys,
    update_api_key_status,
)


class APIKeyService:
    def __init__(self):
        self._keys: APIKeyModule = APIKeyModuleImpl(
            repository=SqlAPIKeyRepository(transactions.current_session),
            generator=SecureAPIKeyGenerator(),
            hasher=HMACAPIKeyHasher(SETTINGS.SECRET_KEY),
        )
        self._realtime = RealtimeService()

    async def authenticate(self, api_key: str) -> UserResponse:
        operation = authenticate_api_key.AuthenticateAPIKey(
            keys=self._keys,
            user=UserModuleImpl(SqlUserRepository(transactions.current_session)),
            credential=CredentialModuleImpl(
                SqlCredentialRepository(transactions.current_session), StoredPasswordHasher()
            ),
            identity=IdentityModuleImpl(SqlIdentityRepository(transactions.current_session)),
        )
        result = await transactions.execute(operation, authenticate_api_key.Input(api_key))
        user = UserResponse.model_validate(result.user)
        user.has_password = result.has_password
        user.oauth_providers = list(result.oauth_providers)
        return user

    async def _publish(
        self, user_id: int, event: APIKeyRealtimeEventType, key: APIKeyInfo
    ) -> APIKeyResponse:
        response = APIKeyResponse.model_validate(key)
        await self._realtime.publish_user_notification(
            user_id=user_id, event_type=event, payload={"api_key": response.model_dump(mode="json")}
        )
        return response

    @observe_service("api_key.create")
    async def create_api_key(self, *, user_id: int, form: APIKeyCreateForm) -> APIKeyCreateResponse:
        result = await transactions.execute(
            create_api_key.CreateAPIKey(self._keys),
            create_api_key.Input(user_id, form.name, form.expires_at),
            integrity_error=KeyCreationFailed,
        )
        key = await self._publish(user_id, APIKeyRealtimeEventType.CREATED, result.key)
        return APIKeyCreateResponse(api_key=result.api_key, key=key)

    @observe_service("api_key.list")
    async def list_api_keys(self, *, user_id: int) -> APIKeysResponse:
        result = await transactions.execute(
            list_api_keys.ListAPIKeys(self._keys), list_api_keys.Input(user_id)
        )
        return APIKeysResponse(items=[APIKeyResponse.model_validate(key) for key in result.items])

    @observe_service("api_key.delete")
    async def delete_api_key(self, *, user_id: int, api_key_id: int) -> APIKeyResponse:
        result = await transactions.execute(
            delete_api_key.DeleteAPIKey(self._keys), delete_api_key.Input(user_id, api_key_id)
        )
        return await self._publish(user_id, APIKeyRealtimeEventType.DELETED, result.key)

    @observe_service("api_key.update_status")
    async def update_api_key_status(
        self,
        *,
        user_id: int,
        api_key_id: int,
        form: APIKeyStatusUpdateForm,
    ) -> APIKeyResponse:
        result = await transactions.execute(
            update_api_key_status.UpdateAPIKeyStatus(self._keys),
            update_api_key_status.Input(user_id, api_key_id, form.enabled),
        )
        return await self._publish(user_id, APIKeyRealtimeEventType.STATUS_UPDATED, result.key)
