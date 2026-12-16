import asyncio
from unittest.mock import AsyncMock, Mock, call

import pytest

from app.modules.billing.checkout.interface import CheckoutStatus
from app.modules.billing.webhook.interface import WebhookEvent
from app.usecases.billing_subscription.checkout_status import (
    GetCheckoutStatus,
    Input as CheckoutInput,
)
from app.usecases.billing_webhook.receive import Input as WebhookInput, ReceiveWebhook


@pytest.mark.parametrize("status", ["complete", "open", "expired"])
def test_checkout_sync_depends_on_completion_even_when_unpaid(status):
    checkout, subscriptions = AsyncMock(), AsyncMock()
    result = CheckoutStatus("cs", status, paid=False)
    checkout.checkout_status.return_value = result
    operation = GetCheckoutStatus(checkout, subscriptions)

    assert asyncio.run(operation.execute(CheckoutInput(7, "cs"))).result == result
    if status == "complete":
        subscriptions.sync_subscription.assert_awaited_once_with(7)
    else:
        subscriptions.sync_subscription.assert_not_awaited()


@pytest.mark.parametrize("accepted, active", [(False, False), (True, False), (True, True)])
def test_webhook_sync_requires_a_verified_event_and_recipient_but_no_notice(accepted, active):
    calls = Mock()
    webhook, accounts, subscriptions = AsyncMock(), AsyncMock(), AsyncMock()
    for name, port in (
        ("webhook", webhook),
        ("accounts", accounts),
        ("subscriptions", subscriptions),
    ):
        calls.attach_mock(port, name)
    event = WebhookEvent(7, "customer", notice=None)
    webhook.verify_webhook.return_value = event if accepted else None
    accounts.notification_recipient.return_value = {"name": "Alice"} if active else None
    webhook.notification_plan.return_value = None
    operation = ReceiveWebhook(webhook, subscriptions, accounts, AsyncMock(), AsyncMock(), Mock())
    data = WebhookInput(AsyncMock(), "signature")

    asyncio.run(operation.execute(data))

    expected = [call.webhook.verify_webhook(data.chunks, data.signature)]
    if accepted:
        expected.append(call.accounts.notification_recipient(7))
    if active:
        expected.extend(
            [call.subscriptions.sync_subscription(7), call.webhook.notification_plan(event)]
        )
    assert calls.mock_calls == expected
