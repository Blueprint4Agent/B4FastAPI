"""Confirmed lifecycle delivery is durable, private and selectively enabled."""

import asyncio
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.config.runtime import billing_config, mail_config
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.billing.subscription.interface import BillingSubscriptionModule
from app.modules.billing.webhook.exceptions import WebhookInvalid
from app.modules.notification.common.domain.mail import MailDelivery
from app.modules.notification.outbox.domain.outbox import Notice
from app.modules.notification.outbox.domain.publisher import OutboxWakeup
from app.modules.notification.outbox.infrastructure.repository import notification_id
from app.modules.notification.outbox.infrastructure.schema import NotificationRow as Notification
from app.modules.notification.outbox.repository import NotificationRepository
from app.modules.user.directory.interface import DirectoryModule
from app.usecases.billing_webhook.receive import Input as ReceiveWebhookInput, ReceiveWebhook
from app.usecases.notifications.deliver_notifications import deliver_notifications
from app.usecases.notifications.queue_notification import queue_notification

mail_delivery = container().resolve(MailDelivery)
outbox_wakeup = container().resolve(OutboxWakeup)
outbox = container().resolve(NotificationRepository)


def test_outbox_deduplicates_encrypts_and_erases_after_delivery(integration_client, monkeypatch):
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    publish = AsyncMock(side_effect=RuntimeError("offline"))
    send = AsyncMock()
    monkeypatch.setattr(outbox_wakeup, "wake_lifecycle", publish)
    monkeypatch.setattr(mail_delivery, "send_lifecycle_email", send)

    async def scenario():
        for _ in range(2):
            await queue_notification(
                "deleted:1", "account_deleted", email="a@example.com", name="User", language="ko"
            )
        async with get_db() as db:
            rows = list((await db.scalars(select(Notification))).all())
            assert len(rows) == 1
            assert "a@example.com" not in rows[0].payload
        await deliver_notifications()
        await deliver_notifications()
        send.assert_awaited_once()
        assert send.call_args.kwargs["language"] == "ko"
        async with get_db() as db:
            row = await db.get(Notification, rows[0].id)
            assert row.state == "sent" and row.payload is None

    asyncio.run(scenario())


def test_claim_excludes_other_workers_and_expired_payloads(integration_client):
    async def scenario():
        await outbox.enqueue(Notice("lease", "account_deleted", "a@example.com"), None)
        claimed = await outbox.claim()
        assert claimed is not None
        assert await outbox.claim() is None
        await outbox.finish(claimed, state="pending", error="delivery_failed")
        assert await outbox.claim() is None  # backoff
        await outbox.enqueue(Notice("expired", "account_deleted", "a@example.com"), None)
        async with get_db() as db:
            expired = await db.get(Notification, notification_id("expired"))
            expired.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await db.commit()
        assert await outbox.claim() is None
        async with get_db() as db:
            assert (await db.get(Notification, expired.id)).payload is None

    asyncio.run(scenario())


def test_disabled_mail_has_no_publication(monkeypatch):
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
    publish = AsyncMock()
    monkeypatch.setattr(outbox_wakeup, "wake_lifecycle", publish)
    asyncio.run(queue_notification("disabled", "account_deleted", email="a@example.com", name="A"))
    publish.assert_not_called()


def test_signed_webhook_rejects_tampering_and_ignores_failure_renewal(monkeypatch, sample_user):
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", True)
    monkeypatch.setattr(billing_config, "STRIPE_SECRET_KEY", "sk_test_fixture")
    monkeypatch.setattr(billing_config, "STRIPE_WEBHOOK_SECRET", "whsec_fixture")
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    sync = AsyncMock()

    monkeypatch.setattr(container().resolve(BillingSubscriptionModule), "sync_subscription", sync)
    queue = AsyncMock()
    monkeypatch.setattr("app.modules.notification.outbox.module.OutboxModuleImpl.enqueue", queue)
    monkeypatch.setattr(
        "app.modules.billing.common.infrastructure.repository.SqlCustomerRepository.owner_id",
        AsyncMock(return_value=sample_user.id),
    )
    monkeypatch.setattr(
        container().resolve(DirectoryModule),
        "notification_recipient",
        AsyncMock(return_value={"email": sample_user.email, "name": sample_user.name}),
    )

    async def stream(payload):
        yield payload[:20]
        yield payload[20:]

    async def scenario():
        for kind in ["invoice.payment_failed", "invoice.paid"]:
            payload = json.dumps(
                {
                    "id": "evt_fixture",
                    "type": kind,
                    "livemode": False,
                    "data": {
                        "object": {
                            "customer": "cus_fixture",
                            "status": "paid",
                            "billing_reason": "subscription_cycle",
                        }
                    },
                }
            ).encode()
            stamp = str(int(time.time()))
            signature = hmac.new(
                b"whsec_fixture", stamp.encode() + b"." + payload, hashlib.sha256
            ).hexdigest()
            header = f"t={stamp},v1={signature}"
            await (
                container()
                .resolve(ReceiveWebhook)
                .execute(ReceiveWebhookInput(stream(payload), header))
            )
            with pytest.raises(WebhookInvalid):
                await (
                    container()
                    .resolve(ReceiveWebhook)
                    .execute(ReceiveWebhookInput(stream(payload + b" "), header))
                )
        assert sync.await_count == 2
        queue.assert_not_called()

    asyncio.run(scenario())
