import logging

from app.modules.notification.common.domain.mail import MailDelivery

from .domain.outbox import DeliveryClaim, Notice
from .domain.policy import DeliveryPolicy
from .domain.publisher import MailJobPublisher
from .interface import NotificationModule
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
