"""Map the user repository's existing read models and atomic profile writes to plain data."""

from app.core.error import AuthException
from app.models.user import Users

from ..repository import AccountRepository


class SqlAccountRepository(AccountRepository):
    async def profile(self, user_id: int) -> dict | None:
        account = await Users.get_user_response_by_id(user_id)
        return account.model_dump() if account else None

    async def update_profile(self, user_id: int, changes: dict) -> dict | None:
        shortcuts = changes.get("keyboard_shortcuts")
        result = await Users.update_user_profile(
            user_id=user_id,
            name=changes.get("name"),
            profile_image_url=changes.get("profile_image_url"),
            update_name="name" in changes,
            update_profile_image_url="profile_image_url" in changes,
            keyboard_shortcuts=shortcuts,
            update_keyboard_shortcuts="keyboard_shortcuts" in changes,
            bio=changes.get("bio"),
            location=changes.get("location"),
            update_bio="bio" in changes,
            update_location="location" in changes,
        )
        return result.model_dump() if result else None

    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> dict:
        result = await Users.list_admin_users(
            page=page,
            page_size=page_size,
            search=search,
            role=role,
            is_active=is_active,
        )
        return result.model_dump()

    async def role_stats(self) -> dict[str, int]:
        return await Users.get_user_role_stats()

    async def provision(
        self, email: str, name: str, title: str, body: str
    ) -> tuple[dict | None, int | None, bool]:
        user = await Users.get_user_response_by_email(email)
        if user is None:
            try:
                await Users.create_oauth_user(
                    email=email,
                    name=name,
                    provider="bootstrap",
                    identifier=email,
                    is_verified=True,
                    role="admin",
                    welcome_title=title,
                    welcome_body=body,
                )
            except AuthException:
                # A concurrent startup may already have created the identity.
                pass
            user = await Users.get_user_response_by_email(email)
        identity = await Users.get_auth_user_by_identity("bootstrap", email)
        return (
            user.model_dump() if user else None,
            identity.id if identity else None,
            identity is not None and identity.password_hash is not None,
        )
