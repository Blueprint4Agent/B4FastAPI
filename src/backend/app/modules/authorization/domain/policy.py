from dataclasses import dataclass

from app.modules.authorization.exceptions import (
    CredentialOwnerMismatch,
    CredentialsRequired,
    EmailDisabled,
    InsufficientRole,
    LoginDisabled,
    SessionRequired,
)


class AuthorizationPolicy:
    @staticmethod
    def require_principal(*, present: bool, session_only: bool) -> None:
        if not present:
            if session_only:
                raise SessionRequired()
            raise CredentialsRequired()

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
    def require_non_bootstrap_account(*, is_bootstrap: bool) -> None:
        if is_bootstrap:
            raise InsufficientRole()


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    mode: str
    login: bool
    demo: bool
    email: bool
    oauth: bool
    billing: bool

    @property
    def requires_bootstrap_check(self) -> bool:
        return self.mode == "production"

    @property
    def allows_bootstrap(self) -> bool:
        return self.mode == "development" and not self.login

    def require_login(self) -> None:
        if not self.login:
            raise LoginDisabled()

    def require_email(self) -> None:
        self.require_login()
        if not self.email:
            raise EmailDisabled()

    def require_bootstrap(self) -> None:
        if not self.allows_bootstrap:
            raise ValueError("Bootstrap requires development mode with login disabled.")
