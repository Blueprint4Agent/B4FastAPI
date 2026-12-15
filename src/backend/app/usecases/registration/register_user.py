from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.email import Email
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.inbox.interface import InboxModule
from app.modules.notification.interface import NotificationModule
from app.modules.user.exceptions import InvalidRegistration
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: Email
    name: str
    password: str = field(repr=False)
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    id: int
    email: str
    name: str
    role: str
    created_at: datetime
    is_verified: bool


class RegisterUser(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        credential: CredentialModule,
        identity: IdentityModule,
        inbox: InboxModule,
        verification: VerificationModule,
        notification: NotificationModule,
        *,
        access: AccessSettings,
    ):
        self._verification_required = access.email
        self._user = user
        self._credential = credential
        self._identity = identity
        self._inbox = inbox
        self._verification = verification
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        create_password = self._credential.prepare_create(data.password)
        user = await self._user.create(
            data.email, data.name, verification_required=self._verification_required
        )
        await create_password(user.id)
        await self._identity.register_email(user.id, data.email)
        await self._inbox.welcome(user.id)
        return Output(user.id, user.email, user.name, user.role, user.created_at, user.is_verified)

    async def after_commit(self, data: Input, result: Output) -> None:
        if not result.is_verified:
            token = await self._verification.issue(result.id)
            await self._notification.request_verification(
                result.email, result.name, token, data.language
            )


@errors("LOGIN_DISABLED", "EMAIL_ALREADY_EXISTS", "SIGNUP_FAILED")
@inject
async def signup(
    *,
    email: Email | str,
    name: str,
    password: str,
    language: str,
    operation: RegisterUser,
    transactions: Transactions,
    access: AccessSettings,
) -> Output:
    data = Input(Email.parse(email), name, password, language)
    access.require_login()
    return await transactions.execute(operation, data, integrity_error=InvalidRegistration)
