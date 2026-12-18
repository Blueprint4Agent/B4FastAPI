from app.common.logging import report_error

from .domain.code import VerificationCode
from .domain.policy import EmailCodePolicy
from .exceptions import (
    DeletionCodeThrottled,
    InvalidDeletionCode,
    InvalidEmailLink,
    InvalidPasswordCode,
    InvalidResetLink,
    PasswordCodeThrottled,
)
from .interface import CodeWindow, VerificationModule
from .repository import VerificationRepository


class VerificationModuleImpl(VerificationModule):
    def __init__(self, repository: VerificationRepository):
        self._repository = repository

    def code_window(self) -> CodeWindow:
        return CodeWindow(
            expires_in=EmailCodePolicy.TTL_SECONDS,
            retry_after=EmailCodePolicy.COOLDOWN_SECONDS,
        )

    async def issue(self, user_id: int) -> str:
        return await self._repository.issue(user_id)

    async def issue_password_code(self, user_id: int) -> str:
        code, wait = await self._repository.issue_code(user_id, "password_change")
        if code is None:
            raise PasswordCodeThrottled(remaining_seconds=wait)
        return VerificationCode(code).value

    async def issue_deletion_code(self, user_id: int) -> str:
        code, wait = await self._repository.issue_code(user_id, "account_delete")
        if code is None:
            raise DeletionCodeThrottled(remaining_seconds=wait)
        return VerificationCode(code).value

    async def check_password_code(self, user_id: int, code: str) -> None:
        if not await self._repository.verify_code(
            user_id, VerificationCode(code).value, "password_change", consume=False
        ):
            raise InvalidPasswordCode()

    async def check_deletion_code(self, user_id: int, code: str) -> None:
        if not await self._repository.verify_code(
            user_id, VerificationCode(code).value, "account_delete", consume=False
        ):
            raise InvalidDeletionCode()

    async def consume_password_code(self, user_id: int, code: str) -> None:
        if not await self._repository.verify_code(
            user_id, VerificationCode(code).value, "password_change", consume=True
        ):
            raise InvalidPasswordCode()

    async def consume_deletion_code(self, user_id: int, code: str) -> None:
        if not await self._repository.verify_code(
            user_id, VerificationCode(code).value, "account_delete", consume=True
        ):
            raise InvalidDeletionCode()

    async def issue_reset(self, user_id: int) -> str:
        return await self._repository.issue_reset(user_id)

    async def consume_email(self, token: str) -> int:
        user_id = await self._repository.consume_email(token)
        if user_id is None:
            raise InvalidEmailLink()
        return user_id

    async def consume_reset(self, token: str) -> int:
        user_id = await self._repository.consume_reset(token)
        if user_id is None:
            raise InvalidResetLink()
        return user_id

    async def clear(self, user_id: int) -> None:
        await self._repository.clear(user_id)

    async def cleanup_deleted(self, user_id: int) -> None:
        try:
            await self.clear(user_id)
        except Exception as exc:
            report_error(exc, code="VERIFICATION_CLEANUP_FAILED")
