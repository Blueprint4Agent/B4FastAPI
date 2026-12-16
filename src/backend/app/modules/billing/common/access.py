from contextlib import AbstractAsyncContextManager

from .domain.entity import PaymentRecord
from .domain.policy import BillingPolicy
from .domain.provider import PaymentProvider, PaymentSession
from .exceptions import BillingDisabled, PlanUnavailable
from .interface import BillingSettings, PlanPrice
from .repository import CustomerRepository


def billing_settings(payments: PaymentProvider) -> BillingSettings:
    return BillingSettings(
        payments.enabled and not payments.configuration_errors(),
        payments.livemode,
        payments.publishable_key,
    )


async def validated_price(
    payments: PaymentProvider, session: PaymentSession, plan: str, currency: str, price_id: str
) -> PlanPrice:
    price = await session.price(price_id)
    amount = BillingPolicy.validated_amount(price, plan, currency, payments.livemode)
    return PlanPrice(plan, currency, amount)


def payment_session(payments: PaymentProvider) -> AbstractAsyncContextManager[PaymentSession]:
    if not billing_settings(payments).enabled:
        raise BillingDisabled()
    return payments.session()


async def current_subscriptions(client: PaymentSession, customer_id: str) -> list[PaymentRecord]:
    subscriptions = await client.list_subscriptions(
        params={
            "customer": customer_id,
            "status": "all",
            "limit": 100,
        }
    )
    return BillingPolicy.current_subscriptions(subscriptions)


async def price_id_for(
    payments: PaymentProvider, client: PaymentSession, plan: str, currency: str | None
) -> str:
    if not currency:
        raise PlanUnavailable()
    price_id = payments.price_ids().get((plan, currency))
    if not price_id:
        raise PlanUnavailable()
    await validated_price(payments, client, plan, currency, price_id)
    return price_id


async def portal_configuration_id(payments: PaymentProvider, client: PaymentSession) -> str:
    portal_id = payments.portal_id
    if not portal_id:
        raise PlanUnavailable()
    config = await client.get_portal_configuration(portal_id)
    BillingPolicy.check_portal(config, portal_id, payments.livemode)
    return config.id


async def resolve_customer_id(
    customers: CustomerRepository, payments: PaymentProvider, client: PaymentSession, user_id: int
) -> str:
    livemode = payments.livemode
    row = await customers.reserve(user_id, livemode)
    if row.customer_id:
        return row.customer_id
    BillingPolicy.check_reservation(row.created_at)
    customer = await client.create_customer(
        params={"metadata": {"billing_identity": row.creation_key, "user_id": str(user_id)}},
        idempotency_key=f"billing-customer:{row.creation_key}",
    )
    return await customers.bind(user_id, livemode, customer.id)
