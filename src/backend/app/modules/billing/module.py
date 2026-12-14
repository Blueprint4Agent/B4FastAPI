from contextlib import AbstractAsyncContextManager

from .domain.entity import PaymentRecord
from .domain.policy import BillingPolicy
from .domain.provider import PaymentProvider, PaymentSession
from .exceptions import (
    BillingDisabled,
    PlanUnavailable,
    ProviderUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from .interface import (
    BillingModule,
    BillingSettings,
    CardSetup,
    CardStatus,
    HostedSetup,
    HostedStatus,
    MethodPage,
    MethodSummary,
    PlanCatalog,
    PlanPrice,
    Profile,
)
from .repository import BillingRepository


class BillingModuleImpl(BillingModule):
    def __init__(self, repository: BillingRepository, payments: PaymentProvider):
        self._payments = payments
        self._repository = repository

    async def authorize_deletion(self, user_id: int) -> None:
        BillingPolicy.authorize_deletion(await self._repository.has_checkout(user_id))

    def config(self) -> BillingSettings:
        provider = self._payments
        return BillingSettings(
            provider.enabled and not provider.configuration_errors(),
            provider.livemode,
            provider.publishable_key,
        )

    async def price(
        self, session: PaymentSession, plan: str, currency: str, price_id: str
    ) -> PlanPrice:
        price = await session.price(price_id)
        amount = BillingPolicy.validated_amount(price, plan, currency, self._payments.livemode)
        return PlanPrice(plan, currency, amount)

    async def plans(self) -> PlanCatalog:
        config = self.config()
        if not config.enabled:
            return PlanCatalog(False, config.livemode, ())
        async with self._payments.session() as session:
            prices = [
                await self.price(session, plan, currency, price_id)
                for (plan, currency), price_id in self._payments.price_ids().items()
            ]
        return PlanCatalog(True, config.livemode, tuple(prices))

    def _provider(self) -> AbstractAsyncContextManager[PaymentSession]:
        if not self.config().enabled:
            raise BillingDisabled()
        return self._payments.session()

    async def customer_id(self, client: PaymentSession, user_id: int) -> str:
        livemode = self._payments.livemode
        row = await self._repository.reserve(user_id, livemode)
        if row.customer_id:
            return row.customer_id
        BillingPolicy.check_reservation(row.created_at)
        customer = await client.create_customer(
            params={"metadata": {"billing_identity": row.creation_key, "user_id": str(user_id)}},
            idempotency_key=f"billing-customer:{row.creation_key}",
        )
        return await self._repository.bind(user_id, livemode, customer.id)

    async def create_setup(self, user_id: int, request_id: str) -> HostedSetup:
        async with self._provider() as client:
            customer_id = await self.customer_id(client, user_id)
            session = await client.create_checkout_session(
                params={
                    "mode": "setup",
                    "customer": customer_id,
                    "client_reference_id": str(user_id),
                    "payment_method_types": ["card", "link"],
                    **self._payments.setup_urls(),
                    "setup_intent_data": {"metadata": {"user_id": str(user_id)}},
                },
                idempotency_key=f"billing-setup:{customer_id}:{request_id}",
            )
            if not session.url:
                raise ProviderUnavailable()
            return HostedSetup(id=session.id, url=session.url)

    async def setup_status(self, user_id: int, session_id: str) -> HostedStatus:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if row is None or row.customer_id is None:
                raise SessionNotFound()
            session = await client.get_checkout_session(
                session_id, params={"expand": ["setup_intent"]}
            )
            registered = BillingPolicy.hosted_registration(
                session, user_id, row.customer_id, row.livemode
            )
            return HostedStatus(id=session.id, status=session.status, registered=registered)

    async def list_payment_methods(
        self,
        user_id: int,
        method_type: str,
        limit: int,
        starting_after: str | None,
    ) -> MethodPage:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if row is None or row.customer_id is None:
                return MethodPage(items=(), has_more=False)
            params = {"type": method_type, "limit": limit}
            if starting_after:
                params["starting_after"] = starting_after
            methods = await client.list_customer_methods(row.customer_id, params=params)
            items = []
            for method in methods.data:
                card = method.card if method.type == "card" else None
                items.append(
                    MethodSummary(
                        id=method.id,
                        type=method.type,
                        brand=card.brand if card else None,
                        last4=card.last4 if card else None,
                        exp_month=card.exp_month if card else None,
                        exp_year=card.exp_year if card else None,
                    )
                )
            return MethodPage(
                items=tuple(items),
                has_more=methods.has_more,
                next_cursor=items[-1].id if methods.has_more and items else None,
            )

    async def current_subscriptions(
        self, client: PaymentSession, customer_id: str
    ) -> list[PaymentRecord]:
        subscriptions = await client.list_subscriptions(
            params={
                "customer": customer_id,
                "status": "all",
                "limit": 100,
            }
        )
        return BillingPolicy.current_subscriptions(subscriptions)

    async def profile(self, user_id: int) -> Profile:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                return Profile(portal_enabled=bool(self._payments.portal_id))
            customer = await client.get_customer(row.customer_id)
            if getattr(customer, "deleted", False):
                raise ReconciliationRequired()
            address = getattr(customer, "address", None)
            subscriptions = await self.current_subscriptions(client, row.customer_id)
            fields = {
                key: getattr(address, key, None) or ""
                for key in ("line1", "line2", "city", "state", "postal_code", "country")
            }
            return Profile(
                email=getattr(customer, "email", None),
                name=getattr(customer, "name", None),
                address=tuple(value for value in fields.values() if value),
                address_fields=fields,
                default_payment_method=BillingPolicy.default_method(customer, subscriptions),
                portal_enabled=bool(self._payments.portal_id),
            )

    async def update_profile(
        self, user_id: int, request_id: str, email: str, name: str, address: dict[str, str]
    ) -> Profile:
        async with self._provider() as client:
            customer_id = await self.customer_id(client, user_id)
            async with self._repository.locked(user_id, self._payments.livemode) as row:
                if not row or row.customer_id != customer_id:
                    raise SessionNotFound()
                await client.update_customer(
                    customer_id,
                    params={
                        "email": email.strip(),
                        "name": name.strip(),
                        "address": address,
                    },
                    idempotency_key=f"profile:{customer_id}:{request_id}",
                )
        return await self.profile(user_id)

    async def manage_method(
        self, user_id: int, method_id: str, request_id: str, action: str
    ) -> Profile:
        async with (
            self._provider() as client,
            self._repository.locked(user_id, self._payments.livemode) as row,
        ):
            if not row or not row.customer_id:
                raise SessionNotFound()
            method = await client.get_payment_method(method_id)
            BillingPolicy.check_owner(method, row.customer_id, self._payments.livemode)
            customer = await client.get_customer(row.customer_id)
            subscriptions = await self.current_subscriptions(client, row.customer_id)
            BillingPolicy.check_method_change(customer, subscriptions, method, method_id, action)
            prefix = f"method:{row.customer_id}:{request_id}"
            if action == "remove":
                await client.detach_payment_method(method_id, idempotency_key=prefix + ":detach")
                if BillingPolicy.default_method(customer, []) == method_id:
                    await client.update_customer(
                        row.customer_id,
                        params={"invoice_settings": {"default_payment_method": ""}},
                        idempotency_key=prefix + ":clear",
                    )
            else:
                await client.update_customer(
                    row.customer_id,
                    params={"invoice_settings": {"default_payment_method": method_id}},
                    idempotency_key=prefix + ":customer",
                )
                for subscription in subscriptions:
                    await client.update_subscription(
                        subscription.id,
                        params={"default_payment_method": method_id},
                        idempotency_key=prefix + ":subscription",
                    )
        return await self.profile(user_id)

    async def create_card_setup(self, user_id: int, request_id: str) -> CardSetup:
        if not self.config().publishable_key:
            raise PlanUnavailable()
        async with self._provider() as client:
            customer_id = await self.customer_id(client, user_id)
            intent = await client.create_setup_intent(
                params={
                    "customer": customer_id,
                    "payment_method_types": ["card"],
                    "usage": "off_session",
                    "metadata": {"b4a_user_id": str(user_id)},
                },
                idempotency_key=f"card-setup:{customer_id}:{request_id}",
            )
            return CardSetup(id=intent.id, client_secret=intent.client_secret)

    async def card_setup_status(self, user_id: int, intent_id: str) -> CardStatus:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                raise SessionNotFound()
            intent = await client.get_setup_intent(intent_id)
            BillingPolicy.check_owner(intent, row.customer_id, self._payments.livemode)
            return CardStatus(
                registered=intent.status == "succeeded" and bool(intent.payment_method)
            )
