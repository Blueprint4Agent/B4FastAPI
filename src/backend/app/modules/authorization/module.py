from app.modules.authorization.domain.entity import Principal
from app.modules.authorization.interface import AuthorizationModule


class AuthorizationModuleImpl(AuthorizationModule):
    def authorize(self, role: str, permission: str) -> None:
        Principal(role).authorize(permission)
