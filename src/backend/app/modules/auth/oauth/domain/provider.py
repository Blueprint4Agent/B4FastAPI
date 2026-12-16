from typing import Protocol

from .entity import ProviderIdentity


class OAuthProviderClient(Protocol):
    def authorization_url(self, provider: str, redirect_uri: str, state: str) -> str: ...
    async def fetch_identity(
        self, provider: str, code: str, redirect_uri: str
    ) -> ProviderIdentity: ...
