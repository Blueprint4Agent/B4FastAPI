from dataclasses import dataclass, field
from datetime import datetime

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.notification.interface import NotificationModule
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    token: str = field(repr=False)
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    id: int
    email: str
    name: str
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None


class VerifyEmail(BaseUseCase[Input, Output]):
    def __init__(
        self, user: UserModule, verification: VerificationModule, notification: NotificationModule
    ):
        self._user = user
        self._verification = verification
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = await self._verification.consume_email(data.token)
        user = await self._user.verify_email(user_id)
        return Output(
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

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._notification.welcome(result.email, result.name, data.language)


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
@inject
async def verify(
    *,
    token: str,
    language: str,
    operation: VerifyEmail,
    transactions: Transactions,
    access: AccessSettings,
) -> Output:
    data = Input(token, language)
    access.require_email()
    return await transactions.execute(operation, data)
