from urllib.parse import urljoin

from app.common.config.runtime import application_config, oauth_config
from app.common.redis import get_redis_client
from app.modules.oauth.domain.provider import OAuthProviderClient
from app.modules.oauth.infrastructure.provider import HttpOAuthProvider
from app.modules.oauth.infrastructure.repository import RedisOAuthStateRepository
from app.modules.oauth.repository import OAuthStateRepository

oauth_state: OAuthStateRepository = RedisOAuthStateRepository(
    get_redis_client, oauth_config.OAUTH_STATE_EXPIRE_MINUTES
)
oauth_provider: OAuthProviderClient = HttpOAuthProvider(oauth_config.get_oauth_provider_configs)


def provider_names() -> list[str]:
    return list(oauth_config.get_oauth_provider_configs())


def provider_errors() -> list[str]:
    return oauth_config.get_oauth_validation_errors()


def callback_destination(*, success: bool) -> str:
    path = (
        oauth_config.OAUTH_FRONTEND_SUCCESS_PATH
        if success
        else oauth_config.OAUTH_FRONTEND_FAILURE_PATH
    )
    return urljoin(application_config.APP_BASE_URL.rstrip("/") + "/", path.lstrip("/"))
