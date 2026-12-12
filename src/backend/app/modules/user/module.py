from .domain.entity import Registration, User
from .exceptions import DuplicateEmail, InvalidCredentials
from .interface import UserInfo, UserModule
from .repository import UserRepository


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

    async def create(self, email: str, name: str, *, verification_required: bool) -> UserInfo:
        registration = Registration(email, name, verification_required)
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
