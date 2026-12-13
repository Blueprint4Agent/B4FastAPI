from .domain.policy import OAuthPolicy
from .domain.provider import OAuthProviderClient
from .interface import OAuthModule, OAuthProfile
from .repository import OAuthStateRepository


class OAuthModuleImpl(OAuthModule):
    def __init__(self, states: OAuthStateRepository, client: OAuthProviderClient):
        self._states = states
        self._client = client

    def validate_callback(self, provider: str, code: str, state: str) -> None:
        OAuthPolicy.require_callback(provider, code, state)

    async def start(self, provider: str, redirect_uri: str) -> str:
        state = await self._states.issue(provider)
        return self._client.authorization_url(provider, redirect_uri, state)

    async def authenticate(
        self, provider: str, code: str, state: str, redirect_uri: str
    ) -> OAuthProfile:
        OAuthPolicy.require_state(provider, await self._states.consume(state))
        identity = await self._client.fetch_identity(provider, code, redirect_uri)
        identity.ensure_verified()
        return OAuthProfile(identity.identifier, identity.email, identity.name)
