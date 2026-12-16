"""Real DB lifecycle recovery without an external broker or SMTP server."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select, update

from app.cli.manage_notifications import retry_notification
from app.config.runtime import billing_config, mail_config, session_config
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.notification.common.domain.mail import MailDelivery
from app.modules.notification.outbox.domain.outbox import Notice
from app.modules.notification.outbox.domain.publisher import OutboxWakeup
from app.modules.notification.outbox.infrastructure.repository import notification_id, outbox_cipher
from app.modules.notification.outbox.infrastructure.schema import NotificationRow as Notification
from app.modules.notification.outbox.repository import NotificationRepository
from app.usecases.notifications.deliver_notifications import deliver_notifications
from app.usecases.notifications.list_failures import list_failures
from app.usecases.notifications.queue_notification import queue_notification

mail_delivery = container().resolve(MailDelivery)
outbox_wakeup = container().resolve(OutboxWakeup)
outbox = container().resolve(NotificationRepository)

pytestmark = pytest.mark.primary_data


async def make_notice(key="recovery"):
    await outbox.enqueue(
        Notice(key, "account_deleted", "private@example.com", language="ko", name="Private User"),
        None,
    )
    async with get_db() as db:
        row = await db.get(Notification, notification_id(key))
        return row


async def expire_lease(row):
    async with get_db() as db:
        await db.execute(
            update(Notification)
            .where(Notification.id == row.id)
            .values(leased_until=datetime.now(UTC) - timedelta(seconds=1))
        )
        await db.commit()


def test_abandoned_worker_claims_exhaust_budget_and_reject_stale_completion(integration_client):
    """Scenario: repeated worker crashes stop after five claims and cannot be completed by stale workers."""

    async def scenario():
        # Given: retained notification with crashed workers that never finish.
        await make_notice()
        first = None
        for attempt in range(1, 6):
            row = await outbox.claim()
            assert row.attempts == attempt
            first = first or row
            await expire_lease(row)
        # When: the scanner recovers the fifth abandoned claim.
        assert await outbox.claim() is None
        await outbox.finish(first, state="sent")
        # Then: it remains terminal and inspectable without recipient/payload exposure.
        failures = await list_failures()
        assert len(failures) == 1
        assert failures[0]["state"] == "failed"
        assert failures[0]["error"] == "delivery_unconfirmed"
        assert failures[0]["attempts"] == 5
        assert "payload" not in failures[0] and "email" not in failures[0]
        assert "private@example.com" not in json.dumps(failures, default=str)

    asyncio.run(scenario())


def test_smtp_budget_manual_retry_and_success_erasure(integration_client, monkeypatch, caplog):
    """Scenario: five SMTP failures persist, explicit operator retry keeps expiry and can recover."""
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    send = AsyncMock(side_effect=RuntimeError("SMTP includes private@example.com"))
    monkeypatch.setattr(mail_delivery, "send_lifecycle_email", send)

    async def scenario():
        # Given: a provider which fails repeatedly.
        original = await make_notice()
        for _ in range(5):
            await deliver_notifications()
            async with get_db() as db:
                await db.execute(update(Notification).values(available_at=datetime.now(UTC)))
                await db.commit()
        await deliver_notifications()
        assert send.await_count == 5
        assert (await list_failures())[0]["error"] == "delivery_failed"
        # When: an explicit retry is requested after provider repair.
        assert await retry_notification(original.id)
        assert not await retry_notification(original.id)
        async with get_db() as db:
            stored = await db.get(Notification, original.id)
            assert stored.expires_at.replace(tzinfo=UTC) == original.expires_at.replace(tzinfo=UTC)
        send.side_effect = None
        await deliver_notifications()
        # Then: no recipient remains and terminal success cannot be retried.
        async with get_db() as db:
            stored = await db.get(Notification, original.id)
            assert stored.state == "sent" and stored.payload is None
        assert not await retry_notification(original.id)

    asyncio.run(scenario())
    assert "private@example.com" not in caplog.text
    assert "Lifecycle mail retry requested" in caplog.text
    reports = [r for r in caplog.records if r.name == "uvicorn.app.recovery"]
    assert [(r.levelname, r.error_code) for r in reports] == [
        ("WARNING", "OUTBOX_DELIVERY_RETRY")
    ] * 4 + [("ERROR", "OUTBOX_DELIVERY_EXHAUSTED")]


def test_expiry_and_disabled_mode_prevent_recovery(integration_client, monkeypatch):
    """Scenario: operators cannot revive expired recipients or requeue while email is disabled."""

    async def scenario():
        # Given: a retained terminal failure.
        row = await make_notice()
        async with get_db() as db:
            await db.execute(update(Notification).values(state="failed"))
            await db.commit()
        # When/Then: disabled email and invalid identifiers reject before mutation.
        monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
        with pytest.raises(ValueError):
            await retry_notification(row.id)
        with pytest.raises(ValueError):
            await retry_notification("invalid")
        monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
        async with get_db() as db:
            await db.execute(
                update(Notification).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            await db.commit()
        assert not await retry_notification(row.id)
        assert await outbox.claim() is None
        async with get_db() as db:
            expired = await db.get(Notification, row.id)
            assert expired.state == "expired" and expired.payload is None
        with pytest.raises(ValueError):
            await list_failures(101)

    asyncio.run(scenario())


def test_disabled_delivery_erases_without_smtp(integration_client, monkeypatch):
    """Scenario: disabling email after reservation preserves domain success and erases recipients."""
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
    send = AsyncMock()
    monkeypatch.setattr(mail_delivery, "send_lifecycle_email", send)

    async def scenario():
        # Given: a notification created before email was disabled.
        row = await make_notice()
        # When: the worker scans the durable outbox.
        await deliver_notifications()
        # Then: there is no SMTP side effect or retained address.
        send.assert_not_called()
        async with get_db() as db:
            stored = await db.get(Notification, row.id)
            assert stored.state == "skipped" and stored.payload is None

    asyncio.run(scenario())


@pytest.mark.parametrize("fail_commit", [False, True])
def test_deletion_notice_commits_with_user_removal_and_survives_broker_failure(
    integration_client, monkeypatch, fail_commit, caplog
):
    """Scenario: deletion and encrypted recipient commit together; broker outage cannot undo deletion."""
    from app.modules.user.common.infrastructure.schema import User
    from tests.integration.api.v1.billing.test_billing_integration import login

    # Given: a real account with a validated deletion proof, no outbound broker.
    headers = login(integration_client)
    user = integration_client.get("/api/v1/auth/me", headers=headers).json()
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    monkeypatch.setattr(
        "app.modules.auth.verification.module.VerificationModuleImpl.consume_deletion_code",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        outbox_wakeup,
        "wake_lifecycle",
        AsyncMock(side_effect=RuntimeError("offline")),
    )
    key = f"account-deleted:{user['id']}"
    if fail_commit:
        # A conflicting outbox row forces the actual DB transaction to roll back.
        asyncio.run(make_notice(key))
    # When: confirmed deletion is requested in Korean.
    response = integration_client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers={**headers, "Accept-Language": "ko-KR"},
        json={"email": user["email"], "code": "123456"},
    )
    assert response.status_code == (500 if fail_commit else 204)
    assert caplog.text.count("OUTBOX_WAKE_FAILED") == (0 if fail_commit else 1)

    # Then: either both deletion and notice commit or neither does.
    async def inspect():
        async with get_db() as db:
            present = await db.get(User, user["id"])
            row = await db.scalar(select(Notification))
            assert (present is not None) == fail_commit
            if not fail_commit:
                assert row.kind == "account_deleted" and row.state == "pending"
                assert user["email"] not in row.payload
                payload = json.loads(
                    outbox_cipher(session_config.SECRET_KEY).decrypt(row.payload.encode())
                )
                assert payload["email"] == user["email"] and payload["language"] == "ko"

    asyncio.run(inspect())


def test_previous_dedupe_key_survives_event_key_upgrade(integration_client, monkeypatch):
    """Scenario: delivery records written by the previous version suppress historical event replay."""
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)

    async def scenario():
        # Given: a notification from the previous timestamp/price-key release.
        await queue_notification(
            "old-key", "plan_changed", email="a@example.com", name="A", language="en", plan="Plus"
        )
        # When: the new event-ID policy processes the same historical event.
        await queue_notification(
            "new-event-key",
            "plan_changed",
            previous_key="old-key",
            email="a@example.com",
            name="A",
            language="en",
            plan="Plus",
        )
        # Then: only the existing reservation remains.
        async with get_db() as db:
            assert len(list((await db.scalars(select(Notification))).all())) == 1

    asyncio.run(scenario())


def test_billing_disabled_does_not_suppress_account_deletion(integration_client, monkeypatch):
    """Scenario: billing and account mail share a scan but have separate delivery gates."""
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", False)
    send = AsyncMock()
    monkeypatch.setattr(mail_delivery, "send_lifecycle_email", send)

    async def scenario():
        # Given: reservations for different purposes.
        await make_notice()
        await outbox.enqueue(
            Notice("plan", "plan_changed", "private@example.com", plan="Plus"), None
        )
        # When: the worker drains both.
        await deliver_notifications()
        # Then: only the deletion message is sent and neither address is retained.
        send.assert_awaited_once()
        assert send.await_args.kwargs["kind"] == "account_deleted"
        async with get_db() as db:
            rows = (await db.scalars(select(Notification))).all()
            assert {row.kind: row.state for row in rows} == {
                "account_deleted": "sent",
                "plan_changed": "skipped",
            }
            assert all(row.payload is None for row in rows)

    asyncio.run(scenario())


def test_unreadable_payload_does_not_block_next_delivery(integration_client, monkeypatch, caplog):
    """Scenario: unreadable ciphertext consumes an attempt without stopping the batch."""
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    send = AsyncMock()
    monkeypatch.setattr(mail_delivery, "send_lifecycle_email", send)

    async def scenario():
        # Given: a corrupt record followed by a valid notice.
        damaged = await make_notice("damaged")
        async with get_db() as db:
            await db.execute(
                update(Notification)
                .where(Notification.id == damaged.id)
                .values(payload="invalid-private-payload")
            )
            await db.commit()
        await make_notice("valid")
        # When: processing the batch.
        await deliver_notifications()
        # Then: only the valid record reaches the transport and the first can retry.
        send.assert_awaited_once()
        async with get_db() as db:
            row = await db.get(Notification, damaged.id)
            assert (row.state, row.attempts, row.error) == ("pending", 1, "delivery_failed")
        assert "invalid-private-payload" not in caplog.text

    asyncio.run(scenario())
