from collections.abc import Awaitable, Callable

from app.common.domain.directory import AccountSummary
from app.common.domain.email import Email
from app.common.domain.photo import PhotoReference
from app.modules.user.common.domain.nickname import Nickname
from app.modules.user.common.exceptions import UserNotFound
from app.modules.user.user.exceptions import DuplicateEmail, InvalidCredentials

from .domain.entity import OAuthRegistration, Registration, User
from .domain.policy import UserPolicy
from .interface import UserChangeModule, UserInfo, UserModule
from .repository import UserChangeRepository, UserRepository


def _info(user: User) -> UserInfo:
    return UserInfo(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        created_at=user.created_at,
        is_verified=user.is_verified,
        profile_image_url=user.profile_image_url,
        keyboard_shortcuts=user.keyboard_shortcuts,
        bio=user.bio,
        location=user.location,
    )


class UserModuleImpl(UserModule):
    def __init__(self, repository: UserRepository):
        self._repository = repository

    async def demo_accounts(self) -> list[AccountSummary]:
        return await self._repository.demo_accounts()

    async def contacts(self, user_ids: tuple[int, ...]) -> dict[int, tuple[str, str]]:
        return await self._repository.contacts(user_ids)

    async def active_admin_ids(self) -> tuple[int, ...]:
        return await self._repository.active_admin_ids()

    async def create(self, email: Email, name: str, *, verification_required: bool) -> UserInfo:
        registration = Registration(email, Nickname(name), verification_required)
        if await self._repository.exists_by_email(registration.email):
            raise DuplicateEmail()
        return _info(await self._repository.create(registration))

    async def _get_user(self, user_id: int) -> User:
        user = await self._repository.find_by_id(user_id)
        if user is None:
            raise InvalidCredentials()
        return user

    async def get_by_id(self, user_id: int) -> UserInfo:
        user = await self._get_user(user_id)
        user.ensure_active()
        return _info(user)

    async def login(self, user_id: int | None, *, verification_required: bool) -> UserInfo | None:
        if user_id is None:
            return None
        try:
            user = await self._get_user(user_id)
            user.ensure_login(verification_required)
        except InvalidCredentials:
            # Missing and inactive accounts share the failed login budget.
            return None
        return _info(user)

    async def verification_recipient(self, user_id: int | None) -> UserInfo | None:
        if user_id is None:
            return None
        user = await self._repository.find_by_id(user_id)
        return _info(user) if user and user.can_verify_email() else None

    async def verify_email(self, user_id: int) -> UserInfo:
        if await self.verification_recipient(user_id) is None:
            raise UserNotFound()
        updated = await self._repository.activate_email(user_id)
        if updated is None:
            raise UserNotFound()
        return _info(updated)

    async def reset_recipient(self, user_id: int | None) -> UserInfo | None:
        if user_id is None:
            return None
        try:
            return await self.get_by_id(user_id)
        except InvalidCredentials:
            return None

    async def active_account(self, user_id: int) -> UserInfo:
        try:
            return await self.get_by_id(user_id)
        except InvalidCredentials as error:
            raise UserNotFound() from error

    async def deletion_recipient(self, user_id: int, email: Email | None = None) -> UserInfo:
        user = await self._repository.find_by_id(user_id)
        if user is None:
            raise UserNotFound()
        user.confirm_deletion(email)
        return _info(user)

    async def prepare_deletion(
        self, user_id: int, email: Email
    ) -> Callable[[], Awaitable[PhotoReference | None]]:
        user = await self._repository.find_for_deletion(user_id)
        if user is None:
            raise UserNotFound()
        user.confirm_deletion(email)
        user.ensure_successor(await self._repository.has_other_admin(user.id))

        async def remove() -> PhotoReference | None:
            return await self._repository.delete(user.id)

        return remove

    async def oauth_account(
        self, linked_id: int | None, email: str, name: str
    ) -> tuple[UserInfo, bool]:
        if linked_id is not None:
            return await self.get_by_id(linked_id), False
        address = UserPolicy.oauth_email(email)
        existing = await self._repository.find_by_email(address)
        if existing is not None:
            existing.ensure_active()
            return _info(existing), False
        registration = OAuthRegistration(address, UserPolicy.oauth_nickname(name))
        return _info(await self._repository.create(registration)), True


class UserChangeModuleImpl(UserModuleImpl, UserChangeModule):
    def __init__(self, repository: UserChangeRepository):
        super().__init__(repository)
