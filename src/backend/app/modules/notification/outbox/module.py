from app.common.logging import report_error
from app.modules.notification.common.domain.mail import MailDelivery

from .domain.outbox import DeliveryClaim, Notice
from .domain.policy import DeliveryPolicy
from .domain.publisher import OutboxWakeup
from .interface import OutboxModule
from .repository import NotificationRepository


class OutboxModuleImpl(OutboxModule):
    def __init__(
        self,
        wakeup: OutboxWakeup,
        repository: NotificationRepository,
        delivery: MailDelivery,
        policy: DeliveryPolicy,
    ):
        self._delivery = delivery
        self._policy = policy
        self._repository = repository
        self._wakeup = wakeup

    def record_deletion(self, user_id: int, email: str, language: str) -> None:
        self._repository.record(
            Notice(f"account-deleted:{user_id}", "account_deleted", email, language)
        )

    async def wake_delivery(self) -> None:
        try:
            await self._wakeup.wake_lifecycle()
        except Exception as exc:
            report_error(exc, code="OUTBOX_WAKE_FAILED")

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
        except Exception as exc:
            state = self._policy.failure_state(claim.attempts)
            await self._repository.finish(claim, state=state, error="delivery_failed")
            report_error(
                exc,
                code="OUTBOX_DELIVERY_EXHAUSTED" if state == "failed" else "OUTBOX_DELIVERY_RETRY",
            )
        else:
            await self._repository.finish(claim, state="sent")

    async def failures(self, limit: int) -> list[dict]:
        self._policy.validate_limit(limit)
        return await self._repository.failures(limit)

    async def retry(self, key: str) -> bool:
        self._policy.validate_retry(key)
        return await self._repository.retry(key)
