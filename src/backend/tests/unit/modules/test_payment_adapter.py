import asyncio
from contextlib import asynccontextmanager
from inspect import getmembers, iscoroutinefunction, signature
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.billing.common.domain.provider import PaymentSession
from app.modules.billing.common.domain.records import Invoice, Page
from app.modules.billing.common.exceptions import ProviderUnavailable, SessionNotFound
from app.modules.billing.common.infrastructure.stripe import mapper
from app.modules.billing.common.infrastructure.stripe.session import StripeSession
from app.modules.billing.invoice.module import BillingInvoiceModuleImpl


def test_session_matches_payment_operations():
    for name, contract in getmembers(PaymentSession, iscoroutinefunction):
        assert signature(getattr(StripeSession, name)) == signature(contract), name


def test_invoice_module_accepts_an_alternative_provider():
    owner = SimpleNamespace(customer_id="buyer-42", livemode=False)
    customers = SimpleNamespace(get=AsyncMock(return_value=owner))
    invoice = Invoice(
        id="order-1",
        customer="buyer-42",
        livemode=False,
        number=None,
        created=123,
        status="paid",
        currency="usd",
        subtotal=100,
        total=100,
        amount_paid=100,
        amount_due=0,
        url="https://example.org/order-1",
        pdf_url=None,
        lines=(),
        lines_has_more=False,
    )
    client = SimpleNamespace(list_invoices=AsyncMock(return_value=Page((invoice,), False)))

    @asynccontextmanager
    async def session():
        yield client

    provider = SimpleNamespace(
        session=session,
        enabled=True,
        livemode=False,
        publishable_key=None,
        configuration_errors=lambda: [],
    )
    module = BillingInvoiceModuleImpl(customers, provider)
    page = asyncio.run(module.list_invoices(42, 10, None))
    client.list_invoices.assert_awaited_once_with("buyer-42", 10, None)
    assert page.items[0].url == invoice.url
    assert page.items[0].id == "order-1"
    owner.customer_id = "unrelated"
    with pytest.raises(SessionNotFound):
        asyncio.run(module.list_invoices(42, 10, None))


def test_payment_link_cannot_be_misread_as_a_zero_amount_invoice():
    payload = {
        "customer": "buyer",
        "livemode": False,
        "hosted_invoice_url": "https://untrusted.example/",
    }
    assert mapper.payment_link(payload).url is None
    with pytest.raises(ProviderUnavailable):
        mapper.invoice(payload)


@pytest.mark.parametrize("payload", [{"id": "sub"}, {"status": "active"}])
def test_incomplete_subscription_cannot_replace_a_snapshot(payload):
    with pytest.raises(ProviderUnavailable):
        mapper.subscription(payload)
