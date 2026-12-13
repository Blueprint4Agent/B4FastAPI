"""Lifecycle event -> encrypted outbox -> bounded SMTP delivery."""

import hashlib
import json

from app.common.access import access_policy
from app.common.notifications import cipher, notification_row
from app.core.mail.queue import MAIL_QUEUE_SERVICE
from app.core.mail.service import MAIL_SERVICE
from app.core.observability.logging import get_logger
from app.models.notification import MAX_DELIVERY_ATTEMPTS, Notifications
from app.modules.notification.infrastructure.repository import (
    NotificationKind,
)

logger = get_logger("app.service.notifications")


async def wake_notifications() -> None:
    try:
        await MAIL_QUEUE_SERVICE.wake_lifecycle()
    except Exception:
        # Beat will recover; do not undo the committed domain result.
        logger.warning("Notification wake-up unavailable; durable outbox retained.")


async def queue_notification(
    key: str, kind: NotificationKind, *, previous_key: str | None = None, **payload: str
) -> None:
    if not access_policy().email:
        return
    if previous_key and await Notifications.exists(
        hashlib.sha256(previous_key.encode()).hexdigest()
    ):
        return
    await Notifications.add(notification_row(key, kind, **payload))
    await wake_notifications()


async def deliver_notifications() -> None:
    for _ in range(10):
        row = await Notifications.claim()
        if row is None:
            return
        if not access_policy().email or (
            row.kind != "account_deleted" and not access_policy().billing
        ):
            await Notifications.finish(row, state="skipped")
            continue
        try:
            payload = json.loads(cipher().decrypt(row.payload.encode()))
            payload.setdefault("name", "")
            payload.setdefault("plan", "")
            await MAIL_SERVICE.send_lifecycle_email(kind=row.kind, **payload)
        except Exception:
            await Notifications.finish(
                row,
                state="pending" if row.attempts < MAX_DELIVERY_ATTEMPTS else "failed",
                error="delivery_failed",
            )
            logger.warning(
                "Lifecycle mail delivery failed (id=%s, attempt=%s).", row.id, row.attempts
            )
        else:
            await Notifications.finish(row, state="sent")
