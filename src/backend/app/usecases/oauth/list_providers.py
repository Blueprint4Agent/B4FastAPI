from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.oauth.interface import OAuthSettings
from app.usecases.contracts.oauth import (
    OAuthProvider,
    OAuthProviderPublicConfig,
    OAuthProvidersResponse,
)


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID")
@inject
def providers(*, access: AccessSettings, settings: OAuthSettings) -> OAuthProvidersResponse:
    access.require_login()
    return OAuthProvidersResponse(
        providers=[
            OAuthProviderPublicConfig(
                provider=OAuthProvider(name), start_path=f"/api/v1/auth/oauth/{name}/start"
            )
            for name in settings.enabled_providers()
        ]
    )
