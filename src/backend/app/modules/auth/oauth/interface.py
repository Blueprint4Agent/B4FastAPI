from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OAuthProfile:
    identifier: str
    email: str
    name: str


class OAuthModule(Protocol):
    def validate_callback(self, provider: str, code: str, state: str) -> None: ...
    async def start(self, provider: str, redirect_uri: str) -> str: ...
    async def authenticate(
        self, provider: str, code: str, state: str, redirect_uri: str
    ) -> OAuthProfile: ...


class OAuthSettings(Protocol):
    def provider_names(self) -> list[str]: ...
    def enabled_providers(self) -> list[str]: ...
    def require_provider(self, provider: str) -> None: ...
    def callback_destination(self, *, success: bool) -> str: ...
