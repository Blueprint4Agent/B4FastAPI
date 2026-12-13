from app.modules.authorization.exceptions import CredentialOwnerMismatch, InsufficientRole


class AuthorizationPolicy:
    _ALLOWED_ROLES = {
        "admin_access": ("admin",),
        "directory_read": ("admin", "manager"),
    }

    @classmethod
    def require_permission(cls, role: str, permission: str) -> None:
        allowed = cls._ALLOWED_ROLES.get(permission, ())
        if role not in allowed:
            raise InsufficientRole(required_roles=sorted(allowed), current_role=role)

    @staticmethod
    def require_same_owner(token_user_id: int, api_key_user_id: int) -> None:
        if token_user_id != api_key_user_id:
            raise CredentialOwnerMismatch()

    @staticmethod
    def requires_bootstrap_check(app_mode: str) -> bool:
        return app_mode == "production"

    @staticmethod
    def require_non_bootstrap_account(*, is_bootstrap: bool) -> None:
        if is_bootstrap:
            raise InsufficientRole()
