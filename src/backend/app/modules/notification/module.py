import logging
from datetime import UTC, datetime
from typing import Literal

from .domain.mail import MailDelivery, MailFailureArchive, MailOptionsSource
from .domain.outbox import DeliveryClaim, Notice
from .domain.policy import DeliveryPolicy
from .domain.publisher import MailJobPublisher
from .interface import MailDispatchModule, MailJob, NotificationModule
from .repository import NotificationRepository


class NotificationModuleImpl(NotificationModule):
    def __init__(
        self,
        publisher: MailJobPublisher,
        repository: NotificationRepository,
        delivery: MailDelivery,
        policy: DeliveryPolicy,
    ):
        self._delivery = delivery
        self._policy = policy
        self._repository = repository
        self._publisher = publisher

    async def request_verification(self, email: str, name: str, token: str, language: str) -> None:
        await self._publisher.verification(email, name, token, language)

    async def request_password_reset(
        self, email: str, name: str, token: str, language: str
    ) -> None:
        await self._publisher.password_reset(email, name, token, language)

    async def welcome(self, email: str, name: str, language: str) -> None:
        await self._publisher.welcome(email, name, language)

    async def password_change(self, email: str, name: str, code: str, language: str) -> None:
        await self._publisher.password_change(email, name, code, language)

    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None:
        await self._publisher.account_deletion(email, name, code, language)

    def record_deletion(self, user_id: int, email: str, language: str) -> None:
        self._repository.record(
            Notice(f"account-deleted:{user_id}", "account_deleted", email, language)
        )

    async def wake_delivery(self) -> None:
        await self._publisher.wake_delivery()

    async def enqueue(
        self,
        key: str,
        kind: str,
        *,
        email: str,
        name: str,
        language: str,
        plan: str,
        previous_key: str | None,
    ) -> bool:
        if not self._policy.email_enabled:
            return False
        notice = Notice(key, kind, email=email, language=language, name=name, plan=plan)
        return await self._repository.enqueue(notice, previous_key)

    async def deliver_pending(self) -> None:
        for _ in range(self._policy.BATCH_SIZE):
            claim = await self._repository.claim()
            if claim is None:
                return
            await self._deliver(claim)

    async def _deliver(self, claim: DeliveryClaim) -> None:
        if not self._policy.can_deliver(claim.kind):
            await self._repository.finish(claim, state="skipped")
            return
        try:
            recipient = self._repository.recipient(claim)
            await self._delivery.send_lifecycle_email(kind=claim.kind, **recipient)
        except Exception:
            await self._repository.finish(
                claim, state=self._policy.failure_state(claim.attempts), error="delivery_failed"
            )
            logging.getLogger(__name__).warning(
                "Lifecycle mail delivery failed (id=%s, attempt=%s).", claim.id, claim.attempts
            )
        else:
            await self._repository.finish(claim, state="sent")

    async def failures(self, limit: int) -> list[dict]:
        self._policy.validate_limit(limit)
        return await self._repository.failures(limit)

    async def retry(self, key: str) -> bool:
        self._policy.validate_retry(key)
        return await self._repository.retry(key)


class MailDispatchModuleImpl(MailDispatchModule):
    def __init__(
        self, options: MailOptionsSource, delivery: MailDelivery, archive: MailFailureArchive
    ):
        self._options = options
        self._delivery = delivery
        self._archive = archive

    def enabled(self) -> bool:
        return self._options().enabled

    async def send(self, job: MailJob, expires_at: float) -> Literal["expired"] | None:
        if not self.enabled():
            return None
        if expires_at <= datetime.now(UTC).timestamp():
            return "expired"
        await self._delivery.deliver(job)
        return None

    def retry_after(self, attempt: int) -> int | None:
        return self._options().retry_after(attempt)

    def archive(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        self._archive.save(
            task_id=task_id,
            trace_id=trace_id,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=reason,
        )
