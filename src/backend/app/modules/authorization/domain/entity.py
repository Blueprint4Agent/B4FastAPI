from dataclasses import dataclass

from app.modules.authorization.domain.policy import AuthorizationPolicy


@dataclass(frozen=True, slots=True)
class Principal:
    role: str

    def authorize(self, permission: str) -> None:
        AuthorizationPolicy.require_permission(self.role, permission)
