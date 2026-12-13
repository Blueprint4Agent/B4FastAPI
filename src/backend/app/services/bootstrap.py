"""Development-only identity provisioning; never promote an existing normal account."""

from app.common.access import access_policy, bootstrap_profile
from app.common.notifications import welcome_message
from app.common.oauth import provider_names
from app.common.session import tokens
from app.common.web import public_paths
from app.core.error import AuthException
from app.models.user import UserResponse, UserRole, Users


class BootstrapService:
    async def client_config(self, bootstrap_user_id: int | None) -> dict[str, object]:
        """Return client settings with a fresh snapshot/token for the bootstrap user."""
        access = access_policy()
        layout, base_path = public_paths()
        bootstrap_user = (
            await Users.get_user_response_by_id(bootstrap_user_id)
            if not access.login and bootstrap_user_id is not None
            else None
        )
        bootstrap_token = (
            tokens.access_token(subject=str(bootstrap_user.id), email=bootstrap_user.email)
            if bootstrap_user
            else None
        )
        return {
            "api_base_path": "/api/v1",
            "app_mode": access.mode,
            "app_layout": layout,
            "demo_enabled": access.demo,
            "login_enabled": access.login,
            "frontend_base_path": base_path,
            "email_enabled": access.email,
            "oauth_enabled": access.login and access.oauth,
            "billing_enabled": access.billing,
            "oauth_providers": provider_names() if access.login and access.oauth else [],
            "bootstrap_user": bootstrap_user,
            "bootstrap_access_token": bootstrap_token,
        }

    async def initialize(self) -> UserResponse:
        if not access_policy().allows_bootstrap:
            raise ValueError("Bootstrap requires development mode with login disabled.")
        email, name = bootstrap_profile()
        if not email or not name:
            raise ValueError("Bootstrap email and name are required.")
        user = await Users.get_user_response_by_email(email)
        if user is None:
            try:
                await Users.create_oauth_user(
                    email=email,
                    name=name,
                    provider="bootstrap",
                    identifier=email,
                    is_verified=True,
                    role=UserRole.ADMIN,
                    welcome=welcome_message(),
                )
            except AuthException:
                # Another process may have provisioned the identity. Validate it below.
                pass
            user = await Users.get_user_response_by_email(email)
        identity = await Users.get_auth_user_by_identity("bootstrap", email)
        if (
            user is None
            or identity is None
            or identity.id != user.id
            or identity.password_hash is not None
            or identity.role != UserRole.ADMIN
        ):
            raise ValueError(
                "Bootstrap identity conflict: use a dedicated active development admin account."
            )
        return user
