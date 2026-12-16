from dataclasses import asdict

from app.common.domain.email import Email
from app.modules.billing.account.domain.policy import AccountPolicy
from app.modules.billing.common.access import (
    billing_settings,
    current_subscriptions,
    payment_session,
    resolve_customer_id,
)
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.exceptions import (
    PlanUnavailable,
    ProviderUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from app.modules.billing.common.interface import HostedSetup
from app.modules.billing.common.repository import CustomerRepository

from .domain.address import Address
from .interface import (
    AddressFields,
    BillingAccountModule,
    CardSetup,
    CardStatus,
    HostedStatus,
    MethodPage,
    MethodSummary,
    Profile,
)
from .repository import AccountRepository


class BillingAccountModuleImpl(BillingAccountModule):
    def __init__(
        self,
        customers: CustomerRepository,
        repository: AccountRepository,
        payments: PaymentProvider,
    ):
        self._customers = customers
        self._payments = payments
        self._repository = repository

    async def create_setup(self, user_id: int, request_id: str) -> HostedSetup:
        async with payment_session(self._payments) as client:
            customer_id = await resolve_customer_id(
                self._customers, self._payments, client, user_id
            )
            session = await client.create_setup(
                customer_id=customer_id,
                user_id=user_id,
                idempotency_key=f"billing-setup:{customer_id}:{request_id}",
            )
            if not session.url:
                raise ProviderUnavailable()
            return HostedSetup(id=session.id, url=session.url)

    async def setup_status(self, user_id: int, session_id: str) -> HostedStatus:
        async with payment_session(self._payments) as client:
            row = await self._customers.get(user_id, self._payments.livemode)
            if row is None or row.customer_id is None:
                raise SessionNotFound()
            session = await client.get_setup(session_id)
            registered = AccountPolicy.hosted_registration(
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
        async with payment_session(self._payments) as client:
            row = await self._customers.get(user_id, self._payments.livemode)
            if row is None or row.customer_id is None:
                return MethodPage(items=(), has_more=False)
            methods = await client.list_customer_methods(
                row.customer_id, method_type, limit, starting_after
            )
            items = []
            for method in methods.data:
                items.append(
                    MethodSummary(
                        id=method.id,
                        type=method.type,
                        brand=method.brand,
                        last4=method.last4,
                        exp_month=method.exp_month,
                        exp_year=method.exp_year,
                    )
                )
            return MethodPage(
                items=tuple(items),
                has_more=methods.has_more,
                next_cursor=items[-1].id if methods.has_more and items else None,
            )

    async def profile(self, user_id: int) -> Profile:
        async with payment_session(self._payments) as client:
            row = await self._customers.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                return Profile(portal_enabled=bool(self._payments.portal_id))
            customer = await client.get_customer(row.customer_id)
            if customer.deleted:
                raise ReconciliationRequired()
            subscriptions = await current_subscriptions(client, row.customer_id)
            fields = {
                key: customer.address.get(key) or ""
                for key in ("line1", "line2", "city", "state", "postal_code", "country")
            }
            return Profile(
                email=customer.email,
                name=customer.name,
                address=tuple(value for value in fields.values() if value),
                address_fields=fields,
                default_payment_method=AccountPolicy.default_method(customer, subscriptions),
                portal_enabled=bool(self._payments.portal_id),
            )

    async def update_profile(
        self, user_id: int, request_id: str, email: Email, name: str, address: AddressFields
    ) -> Profile:
        billing_email = Email.parse(email)
        billing_address = Address.from_mapping(address)
        async with payment_session(self._payments) as client:
            customer_id = await resolve_customer_id(
                self._customers, self._payments, client, user_id
            )
            async with self._repository.locked(user_id, self._payments.livemode) as row:
                if not row or row.customer_id != customer_id:
                    raise SessionNotFound()
                await client.update_profile(
                    customer_id,
                    email=billing_email.value,
                    name=name.strip(),
                    address=asdict(billing_address),
                    idempotency_key=f"profile:{customer_id}:{request_id}",
                )
        return await self.profile(user_id)

    async def manage_method(
        self, user_id: int, method_id: str, request_id: str, action: str
    ) -> Profile:
        async with (
            payment_session(self._payments) as client,
            self._repository.locked(user_id, self._payments.livemode) as row,
        ):
            if not row or not row.customer_id:
                raise SessionNotFound()
            method = await client.get_payment_method(method_id)
            BillingPolicy.check_owner(method, row.customer_id, self._payments.livemode)
            customer = await client.get_customer(row.customer_id)
            subscriptions = await current_subscriptions(client, row.customer_id)
            AccountPolicy.check_method_change(customer, subscriptions, method, method_id, action)
            prefix = f"method:{row.customer_id}:{request_id}"
            if action == "remove":
                await client.detach_payment_method(method_id, idempotency_key=prefix + ":detach")
                if AccountPolicy.default_method(customer, []) == method_id:
                    await client.set_default_method(
                        row.customer_id, method_id=None, idempotency_key=prefix + ":clear"
                    )
            else:
                await client.set_default_method(
                    row.customer_id, method_id=method_id, idempotency_key=prefix + ":customer"
                )
                for subscription in subscriptions:
                    await client.set_subscription_method(
                        subscription.id,
                        method_id=method_id,
                        idempotency_key=prefix + ":subscription",
                    )
        return await self.profile(user_id)

    async def create_card_setup(self, user_id: int, request_id: str) -> CardSetup:
        if not billing_settings(self._payments).publishable_key:
            raise PlanUnavailable()
        async with payment_session(self._payments) as client:
            customer_id = await resolve_customer_id(
                self._customers, self._payments, client, user_id
            )
            intent = await client.create_setup_intent(
                customer_id=customer_id,
                user_id=user_id,
                idempotency_key=f"card-setup:{customer_id}:{request_id}",
            )
            return CardSetup(id=intent.id, client_secret=intent.client_secret)

    async def card_setup_status(self, user_id: int, intent_id: str) -> CardStatus:
        async with payment_session(self._payments) as client:
            row = await self._customers.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                raise SessionNotFound()
            intent = await client.get_setup_intent(intent_id)
            BillingPolicy.check_owner(intent, row.customer_id, self._payments.livemode)
            return CardStatus(registered=intent.status == "succeeded" and intent.registered)
