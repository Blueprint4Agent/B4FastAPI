from app.modules.authorization.domain.entity import Principal
from app.modules.authorization.domain.policy import AuthorizationPolicy
from app.modules.authorization.interface import AuthorizationModule


class AuthorizationModuleImpl(AuthorizationModule):
    def authorize(self, role: str, permission: str) -> None:
        Principal(role).authorize(permission)

    def verify_credential_owners(self, token_user_id: int, api_key_user_id: int) -> None:
        AuthorizationPolicy.require_same_owner(token_user_id, api_key_user_id)

    def requires_bootstrap_check(self, app_mode: str) -> bool:
        return AuthorizationPolicy.requires_bootstrap_check(app_mode)

    def authorize_account(self, *, is_bootstrap: bool) -> None:
        AuthorizationPolicy.require_non_bootstrap_account(is_bootstrap=is_bootstrap)
