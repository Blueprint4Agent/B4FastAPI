from dataclasses import dataclass

from .policy import OAuthPolicy


@dataclass(frozen=True, slots=True)
class ProviderIdentity:
    identifier: str
    email: str
    name: str
    verified: bool

    def ensure_verified(self) -> None:
        OAuthPolicy.require_identity(self.identifier, self.email, self.verified)
