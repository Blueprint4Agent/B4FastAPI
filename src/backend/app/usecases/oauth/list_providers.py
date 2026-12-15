from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.oauth.interface import OAuthSettings


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID")
@inject
def providers(*, access: AccessSettings, settings: OAuthSettings) -> tuple[str, ...]:
    access.require_login()
    return tuple(settings.enabled_providers())
