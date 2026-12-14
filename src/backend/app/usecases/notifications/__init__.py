"""Public lifecycle mail actions for webhooks, workers and operators."""

from app.bindings.notifications import notifications

from .deliver_notifications import DeliverNotifications, Input as DeliveryInput
from .list_failures import Input as ListInput, ListFailures
from .queue_notification import Input as QueueInput, QueueNotification
from .retry_notification import Input as RetryInput, RetryNotification


async def queue_notification(
    key: str,
    kind: str,
    *,
    email: str,
    name: str = "",
    language: str = "en",
    plan: str = "",
    previous_key: str | None = None,
) -> None:
    data = QueueInput(
        key, kind, email=email, name=name, language=language, plan=plan, previous_key=previous_key
    )
    await QueueNotification(notifications()).execute(data)


async def deliver_notifications() -> None:
    await DeliverNotifications(notifications()).execute(DeliveryInput())


async def list_failures(limit: int = 50) -> list[dict]:
    result = await ListFailures(notifications()).execute(ListInput(limit))
    return result.items


async def retry_notification(key: str) -> bool:
    result = await RetryNotification(notifications()).execute(RetryInput(key))
    return result.queued
