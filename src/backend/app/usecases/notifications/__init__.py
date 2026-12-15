"""Public lifecycle mail actions for webhooks, workers and operators."""

from app.injection import inject

from .deliver_notifications import DeliverNotifications, Input as DeliveryInput
from .list_failures import Input as ListInput, ListFailures
from .queue_notification import Input as QueueInput, QueueNotification
from .retry_notification import Input as RetryInput, RetryNotification


@inject
async def queue_notification(
    key: str,
    kind: str,
    *,
    email: str,
    name: str = "",
    language: str = "en",
    plan: str = "",
    previous_key: str | None = None,
    operation: QueueNotification,
) -> None:
    data = QueueInput(
        key, kind, email=email, name=name, language=language, plan=plan, previous_key=previous_key
    )
    await operation.execute(data)


@inject
async def deliver_notifications(*, operation: DeliverNotifications) -> None:
    await operation.execute(DeliveryInput())


@inject
async def list_failures(limit: int = 50, *, operation: ListFailures) -> list[dict]:
    result = await operation.execute(ListInput(limit))
    return result.items


@inject
async def retry_notification(key: str, *, operation: RetryNotification) -> bool:
    result = await operation.execute(RetryInput(key))
    return result.queued
