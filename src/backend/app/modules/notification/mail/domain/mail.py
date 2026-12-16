from typing import Protocol


class MailFailureArchive(Protocol):
    def save(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        """Store one terminal failure per task. Raise OSError on storage failure."""
        ...


class MailQueue(Protocol):
    async def enqueue_signup_verification(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None: ...
    async def enqueue_password_reset(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None: ...
    async def enqueue_welcome(self, *, to_email: str, user_name: str, language: str) -> None: ...
    async def enqueue_account_deletion(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None: ...
    async def enqueue_password_change(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None: ...
