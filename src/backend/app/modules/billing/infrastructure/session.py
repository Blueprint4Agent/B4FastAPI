import stripe

from ..domain.entity import PaymentRecord, Price
from ..exceptions import ProviderUnavailable, SessionNotFound


def _record(value):
    if isinstance(value, stripe.StripeObject):
        value = value.to_dict()
    if isinstance(value, dict):
        return PaymentRecord({key: _record(item) for key, item in value.items()})
    if isinstance(value, list):
        return [_record(item) for item in value]
    return value


class StripeSession:
    def __init__(self, client: stripe.StripeClient):
        self._client = client

    async def price(self, price_id: str) -> Price:
        item = await self._client.v1.prices.retrieve_async(price_id)
        recurring = item.recurring
        return Price(
            item.active,
            item.livemode,
            item.currency,
            item.unit_amount,
            item.billing_scheme,
            getattr(recurring, "interval", None),
            getattr(recurring, "interval_count", None),
            getattr(recurring, "usage_type", None),
        )

    async def get_portal_configuration(self, resource_id: str) -> PaymentRecord:
        return _record(
            await self._client.v1.billing_portal.configurations.retrieve_async(resource_id)
        )

    async def create_portal_session(self, *, params: dict, idempotency_key: str) -> PaymentRecord:
        return _record(
            await self._client.v1.billing_portal.sessions.create_async(
                params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def create_checkout_session(self, *, params: dict, idempotency_key: str) -> PaymentRecord:
        return _record(
            await self._client.v1.checkout.sessions.create_async(
                params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def check_connection(self) -> None:
        """Authenticate with a bounded read and discard the response."""
        await self._client.v1.checkout.sessions.list_async(params={"limit": 1})

    async def get_checkout_session(self, resource_id: str, *, params: dict) -> PaymentRecord:
        try:
            return _record(
                await self._client.v1.checkout.sessions.retrieve_async(resource_id, params=params)
            )
        except stripe.InvalidRequestError as exc:
            if exc.code == "resource_missing":
                raise SessionNotFound() from None
            raise ProviderUnavailable() from None

    async def create_customer(self, *, params: dict, idempotency_key: str) -> PaymentRecord:
        return _record(
            await self._client.v1.customers.create_async(
                params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def list_customer_methods(self, resource_id: str, *, params: dict) -> PaymentRecord:
        return _record(
            await self._client.v1.customers.payment_methods.list_async(resource_id, params=params)
        )

    async def get_customer(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.customers.retrieve_async(resource_id))

    async def update_customer(
        self, resource_id: str, *, params: dict, idempotency_key: str
    ) -> PaymentRecord:
        return _record(
            await self._client.v1.customers.update_async(
                resource_id, params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def list_invoices(self, *, params: dict) -> PaymentRecord:
        return _record(await self._client.v1.invoices.list_async(params=params))

    async def get_invoice(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.invoices.retrieve_async(resource_id))

    async def detach_payment_method(
        self, resource_id: str, *, idempotency_key: str
    ) -> PaymentRecord:
        return _record(
            await self._client.v1.payment_methods.detach_async(
                resource_id, options={"idempotency_key": idempotency_key}
            )
        )

    async def get_payment_method(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.payment_methods.retrieve_async(resource_id))

    async def create_setup_intent(self, *, params: dict, idempotency_key: str) -> PaymentRecord:
        return _record(
            await self._client.v1.setup_intents.create_async(
                params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def get_setup_intent(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.setup_intents.retrieve_async(resource_id))

    async def create_schedule(self, *, params: dict, idempotency_key: str) -> PaymentRecord:
        return _record(
            await self._client.v1.subscription_schedules.create_async(
                params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def release_schedule(
        self, resource_id: str, *, params: dict, idempotency_key: str
    ) -> PaymentRecord:
        return _record(
            await self._client.v1.subscription_schedules.release_async(
                resource_id, params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def get_schedule(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.subscription_schedules.retrieve_async(resource_id))

    async def update_schedule(
        self, resource_id: str, *, params: dict, idempotency_key: str
    ) -> PaymentRecord:
        return _record(
            await self._client.v1.subscription_schedules.update_async(
                resource_id, params=params, options={"idempotency_key": idempotency_key}
            )
        )

    async def list_subscriptions(self, *, params: dict) -> PaymentRecord:
        return _record(await self._client.v1.subscriptions.list_async(params=params))

    async def get_subscription(self, resource_id: str) -> PaymentRecord:
        return _record(await self._client.v1.subscriptions.retrieve_async(resource_id))

    async def update_subscription(
        self, resource_id: str, *, params: dict, idempotency_key: str
    ) -> PaymentRecord:
        return _record(
            await self._client.v1.subscriptions.update_async(
                resource_id, params=params, options={"idempotency_key": idempotency_key}
            )
        )
