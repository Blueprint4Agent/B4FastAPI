from app.modules.authorization.exceptions import InsufficientRole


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
