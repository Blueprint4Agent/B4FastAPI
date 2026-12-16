import stripe

from ...domain import records
from ...domain.entity import Price
from ...exceptions import ProviderUnavailable, SessionNotFound
from . import mapper
from .config import StripeConfig


class StripeSession:
    def __init__(self, client: stripe.StripeClient, config: StripeConfig):
        self._config = config
        self._client = client

    def _setup_urls(self) -> dict[str, str]:
        return {
            "success_url": self._config.STRIPE_SETUP_SUCCESS_URL,
            "cancel_url": self._config.STRIPE_SETUP_CANCEL_URL,
        }

    def _checkout_urls(self) -> dict[str, str]:
        return {
            "success_url": self._config.STRIPE_CHECKOUT_SUCCESS_URL,
            "cancel_url": self._config.STRIPE_CHECKOUT_CANCEL_URL,
        }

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

    async def check_connection(self) -> None:
        await self._client.v1.checkout.sessions.list_async(params={"limit": 1})

    async def get_portal_configuration(self, resource_id: str) -> records.Portal:
        return mapper.portal(
            await self._client.v1.billing_portal.configurations.retrieve_async(resource_id)
        )

    async def get_customer(self, resource_id: str) -> records.Customer:
        return mapper.customer(await self._client.v1.customers.retrieve_async(resource_id))

    async def get_payment_link(self, invoice_id: str) -> records.PaymentLink:
        return mapper.payment_link(await self._client.v1.invoices.retrieve_async(invoice_id))

    async def get_invoice(self, resource_id: str) -> records.Invoice:
        return mapper.invoice(await self._client.v1.invoices.retrieve_async(resource_id))

    async def get_payment_method(self, resource_id: str) -> records.Method:
        return mapper.method(await self._client.v1.payment_methods.retrieve_async(resource_id))

    async def get_setup_intent(self, resource_id: str) -> records.Intent:
        return mapper.intent(await self._client.v1.setup_intents.retrieve_async(resource_id))

    async def get_schedule(self, resource_id: str) -> records.Schedule:
        return mapper.schedule(
            await self._client.v1.subscription_schedules.retrieve_async(resource_id)
        )

    async def get_subscription(self, resource_id: str) -> records.SubscriptionData:
        return mapper.subscription(await self._client.v1.subscriptions.retrieve_async(resource_id))

    async def list_subscriptions(self, customer_id: str) -> records.Page[records.SubscriptionData]:
        return mapper.page(
            await self._client.v1.subscriptions.list_async(
                params={
                    "customer": customer_id,
                    "status": "all",
                    "limit": 100,
                }
            ),
            mapper.subscription,
        )

    async def create_customer(
        self, *, user_id: int, creation_key: str, idempotency_key: str
    ) -> records.Customer:
        params = {"metadata": {"billing_identity": creation_key, "user_id": str(user_id)}}
        result = await self._client.v1.customers.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.customer(result)

    async def create_setup(
        self, *, customer_id: str, user_id: int, idempotency_key: str
    ) -> records.HostedSession:
        params = {
            "mode": "setup",
            "customer": customer_id,
            "client_reference_id": str(user_id),
            "payment_method_types": ["card", "link"],
            **self._setup_urls(),
            "setup_intent_data": {"metadata": {"user_id": str(user_id)}},
        }
        result = await self._client.v1.checkout.sessions.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.hosted(result)

    async def list_customer_methods(
        self, customer_id: str, method_type: str, limit: int, starting_after: str | None
    ) -> records.Page[records.Method]:
        params = {"type": method_type, "limit": limit}
        if starting_after:
            params["starting_after"] = starting_after
        return mapper.page(
            await self._client.v1.customers.payment_methods.list_async(customer_id, params=params),
            mapper.method,
        )

    async def create_setup_intent(
        self, *, customer_id: str, user_id: int, idempotency_key: str
    ) -> records.Intent:
        params = {
            "customer": customer_id,
            "payment_method_types": ["card"],
            "usage": "off_session",
            "metadata": {"b4a_user_id": str(user_id)},
        }
        result = await self._client.v1.setup_intents.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.intent(result)

    async def update_profile(
        self,
        customer_id: str,
        *,
        email: str,
        name: str,
        address: dict[str, str],
        idempotency_key: str,
    ) -> None:
        params = {"email": email, "name": name, "address": address}
        await self._client.v1.customers.update_async(
            customer_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def set_default_method(
        self, customer_id: str, *, method_id: str | None, idempotency_key: str
    ) -> None:
        params = {"invoice_settings": {"default_payment_method": method_id or ""}}
        await self._client.v1.customers.update_async(
            customer_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def set_subscription_method(
        self, subscription_id: str, *, method_id: str, idempotency_key: str
    ) -> None:
        params = {"default_payment_method": method_id}
        await self._client.v1.subscriptions.update_async(
            subscription_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def create_schedule(
        self, subscription_id: str, *, idempotency_key: str
    ) -> records.Schedule:
        params = {"from_subscription": subscription_id}
        result = await self._client.v1.subscription_schedules.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.schedule(result)

    async def set_cancellation(
        self, subscription_id: str, *, cancel: bool, idempotency_key: str
    ) -> None:
        params = {"cancel_at_period_end": cancel, "proration_behavior": "none"}
        await self._client.v1.subscriptions.update_async(
            subscription_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def upgrade_subscription(
        self, subscription_id: str, *, item_id: str, price_id: str, idempotency_key: str
    ) -> records.SubscriptionData:
        params = {
            "items": [{"id": item_id, "price": price_id, "quantity": 1}],
            "payment_behavior": "pending_if_incomplete",
            "proration_behavior": "always_invoice",
            "cancel_at_period_end": False,
        }
        result = await self._client.v1.subscriptions.update_async(
            subscription_id, params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.subscription(result)

    async def schedule_plan(
        self,
        schedule_id: str,
        *,
        start: int,
        end: int,
        current_price_id: str,
        price_id: str,
        interval: str,
        idempotency_key: str,
    ) -> None:
        params = {
            "end_behavior": "release",
            "proration_behavior": "none",
            "metadata": {"b4a_managed": "period_end_v1"},
            "phases": [
                {
                    "start_date": start,
                    "end_date": end,
                    "items": [{"price": current_price_id, "quantity": 1}],
                    "proration_behavior": "none",
                },
                {
                    "start_date": end,
                    "duration": {
                        "interval": interval,
                        "interval_count": 1,
                    },
                    "items": [{"price": price_id, "quantity": 1}],
                    "proration_behavior": "none",
                    "billing_cycle_anchor": "phase_start",
                },
            ],
        }
        await self._client.v1.subscription_schedules.update_async(
            schedule_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def release_schedule(
        self, schedule_id: str, *, preserve_cancel: bool, idempotency_key: str
    ) -> None:
        params = {"preserve_cancel_date": preserve_cancel}
        await self._client.v1.subscription_schedules.release_async(
            schedule_id, params=params, options={"idempotency_key": idempotency_key}
        )

    async def create_checkout(
        self,
        *,
        customer_id: str,
        user_id: int,
        price_id: str,
        expires_at: int,
        idempotency_key: str,
    ) -> records.HostedSession:
        params = {
            "mode": "subscription",
            "customer": customer_id,
            "client_reference_id": str(user_id),
            "line_items": [{"price": price_id, "quantity": 1}],
            "payment_method_types": ["card", "link"],
            **self._checkout_urls(),
            "expires_at": expires_at,
            "subscription_data": {"metadata": {"user_id": str(user_id)}},
        }
        result = await self._client.v1.checkout.sessions.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.hosted(result)

    async def create_portal_session(
        self,
        *,
        customer_id: str,
        configuration_id: str,
        return_url: str,
        flow: str,
        idempotency_key: str,
    ) -> records.HostedSession:
        params = {
            "customer": customer_id,
            "configuration": configuration_id,
            "return_url": return_url,
        }
        if flow == "payment_method_update":
            params["flow_data"] = {
                "type": flow,
                "after_completion": {
                    "type": "redirect",
                    "redirect": {"return_url": return_url},
                },
            }
        result = await self._client.v1.billing_portal.sessions.create_async(
            params=params, options={"idempotency_key": idempotency_key}
        )
        return mapper.hosted(result)

    async def list_invoices(
        self, customer_id: str, limit: int, starting_after: str | None
    ) -> records.Page[records.Invoice]:
        params = {"customer": customer_id, "limit": limit}
        if starting_after:
            params["starting_after"] = starting_after
        return mapper.page(await self._client.v1.invoices.list_async(params=params), mapper.invoice)

    async def detach_payment_method(self, method_id: str, *, idempotency_key: str) -> None:
        await self._client.v1.payment_methods.detach_async(
            method_id, options={"idempotency_key": idempotency_key}
        )

    async def _hosted_session(self, session_id: str, expand: str) -> records.HostedSession:
        try:
            return mapper.hosted(
                await self._client.v1.checkout.sessions.retrieve_async(
                    session_id, params={"expand": [expand]}
                )
            )
        except stripe.InvalidRequestError as exc:
            if exc.code == "resource_missing":
                raise SessionNotFound() from None
            raise ProviderUnavailable() from None

    async def get_setup(self, session_id: str) -> records.HostedSession:
        return await self._hosted_session(session_id, "setup_intent")

    async def get_checkout(self, session_id: str) -> records.HostedSession:
        return await self._hosted_session(session_id, "subscription")
