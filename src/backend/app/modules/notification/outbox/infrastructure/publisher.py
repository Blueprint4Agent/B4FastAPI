from dataclasses import dataclass

from app.config.runtime import billing_config, mail_config
from app.infrastructure.celery.interface import TaskPublisher
from app.modules.notification.common.domain.mail import MailOptionsSource

from ..domain.policy import DeliveryPolicy, OutboxPolicy
from ..domain.publisher import OutboxWakeup


@dataclass
class CeleryOutboxWakeup(OutboxWakeup):
    options: MailOptionsSource
    publisher: TaskPublisher

    async def wake_lifecycle(self) -> None:
        """Wake the durable outbox without placing recipient data in the broker."""
        if self.options().enabled:
            await self.publisher.publish("b4fastapi.notifications.drain", payload={})


def provide_outbox_policy() -> DeliveryPolicy:
    return OutboxPolicy(mail_config.EMAIL_ENABLED, billing_config.STRIPE_ENABLED)
