from app.bindings.oauth import enabled_providers
from app.common.usecase import errors
from app.usecases.contracts.oauth import (
    OAuthProvider,
    OAuthProviderPublicConfig,
    OAuthProvidersResponse,
)


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID")
def providers() -> OAuthProvidersResponse:
    return OAuthProvidersResponse(
        providers=[
            OAuthProviderPublicConfig(
                provider=OAuthProvider(name), start_path=f"/api/v1/auth/oauth/{name}/start"
            )
            for name in enabled_providers()
        ]
    )
