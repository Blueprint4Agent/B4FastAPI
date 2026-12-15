from collections.abc import AsyncIterable
from contextlib import AbstractAsyncContextManager
from dataclasses import asdict
from datetime import UTC, datetime

from app.common.domain.email import Email

from .domain.address import Address
from .domain.entity import PaymentRecord
from .domain.policy import BillingPolicy
from .domain.provider import PaymentProvider, PaymentSession
from .domain.subscription import Subscription
from .domain.webhook import WebhookPolicy
from .exceptions import (
    BillingDisabled,
    ChangeConflict,
    CheckoutConflict,
    PlanUnavailable,
    ProviderUnavailable,
    ReconciliationRequired,
    SessionNotFound,
    WebhookInvalid,
    WebhookUnavailable,
)
from .interface import (
    BillingModule,
    BillingSettings,
    CardSetup,
    CardStatus,
    CheckoutStatus,
    HostedSetup,
    HostedStatus,
    InvoiceDetail,
    InvoiceLine,
    InvoicePage,
    InvoiceSummary,
    MethodPage,
    MethodSummary,
    PlanCatalog,
    PlanPrice,
    Profile,
    SubscriptionInfo,
    WebhookEvent,
    WebhookNotice,
)
from .repository import BillingRepository, LockedSubscription


class BillingModuleImpl(BillingModule):
    def __init__(self, repository: BillingRepository, payments: PaymentProvider):
        self._payments = payments
        self._repository = repository

    async def initialize(self) -> bool:
        async with self._payments.startup_session() as client:
            if client is None:
                return False
            await client.check_connection()
            if self._payments.portal_id:
                await self.portal_configuration_id(client)
            for (plan, currency), price_id in self._payments.price_ids().items():
                await self.price(client, plan, currency, price_id)
        return True

    async def check_connection(self) -> None:
        async with self._provider() as client:
            await client.check_connection()

    async def verify_webhook(
        self, chunks: AsyncIterable[bytes], signature: str
    ) -> WebhookEvent | None:
        payload = bytearray()
        async for chunk in chunks:
            if len(payload) + len(chunk) > WebhookPolicy.MAX_BYTES:
                raise WebhookInvalid()
            payload.extend(chunk)
        if not self._payments.webhook_enabled:
            raise WebhookUnavailable()
        try:
            event = self._payments.verify_webhook(bytes(payload), signature)
        except ValueError:
            raise WebhookInvalid() from None
        mode = self._payments.livemode
        customer_id = WebhookPolicy.customer(event, mode)
        if customer_id is None:
            return None
        user_id = await self._repository.owner_id(customer_id, mode)
        if user_id is None:
            return None
        notice = WebhookPolicy.notice(event)
        return WebhookEvent(
            user_id, customer_id, WebhookNotice(**asdict(notice)) if notice else None
        )

    async def refresh_from_webhook(self, event: WebhookEvent) -> str | None:
        # Always refresh under the same lock as scheduled reconciliation, even without mail.
        await self.sync_subscription(event.user_id)
        notice = event.notice
        if notice is None:
            return None
        async with self._provider() as client:
            if notice.price_id is None:
                # A later subscription supersedes an old cancellation.
                return (
                    None if await self.current_subscriptions(client, event.customer_id) else "Free"
                )
            subscription = await client.get_subscription(notice.subscription_id)
        return WebhookPolicy.confirmed_plan(
            subscription,
            event.customer_id,
            self._payments.livemode,
            notice.price_id,
            notice.kind,
            self._payments.known_prices(),
        )

    async def notification_language(self, customer_id: str) -> str:
        async with self._provider() as client:
            recipient = await client.get_customer(customer_id)
        return WebhookPolicy.language(recipient, customer_id, self._payments.livemode)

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
        self, user_id: int, request_id: str, email: Email, name: str, address: dict[str, str]
    ) -> Profile:
        billing_email = Email.parse(email)
        billing_address = Address.from_mapping(address)
        async with self._provider() as client:
            customer_id = await self.customer_id(client, user_id)
            async with self._repository.locked(user_id, self._payments.livemode) as row:
                if not row or row.customer_id != customer_id:
                    raise SessionNotFound()
                await client.update_customer(
                    customer_id,
                    params={
                        "email": billing_email.value,
                        "name": name.strip(),
                        "address": asdict(billing_address),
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

    async def subscription(self, user_id: int) -> SubscriptionInfo:
        if not self._payments.enabled:
            raise BillingDisabled()
        row = await self._repository.get(user_id, self._payments.livemode)
        if not row or not row.customer_id:
            return SubscriptionInfo(plan="free", status="none")
        if row.subscription_snapshot is not None:
            return SubscriptionInfo(**row.subscription_snapshot)
        # Another worker may have populated the snapshot since this read.
        return await self._sync(user_id, only_missing=True)

    async def reconciliation_user_ids(self) -> list[int]:
        if not self._payments.enabled:
            return []
        return await self._repository.list_reconciliation_user_ids(
            livemode=self._payments.livemode,
            cutoff=datetime.now(UTC) - BillingPolicy.RECONCILIATION_AGE,
            limit=BillingPolicy.RECONCILIATION_LIMIT,
        )

    async def try_sync_subscription(self, user_id: int) -> bool:
        """Isolate each scheduled refresh. Webhook failures still propagate for redelivery."""
        try:
            await self.sync_subscription(user_id)
        except Exception:
            return False
        return True

    async def sync_subscription(self, user_id: int) -> SubscriptionInfo:
        return await self._sync(user_id, only_missing=False)

    async def _sync(self, user_id: int, *, only_missing: bool) -> SubscriptionInfo:
        if not self._payments.enabled:
            raise BillingDisabled()
        async with self._repository.subscription_lock(user_id, self._payments.livemode) as account:
            if account is None:
                return SubscriptionInfo(plan="free", status="none")
            if only_missing and account.snapshot is not None:
                return SubscriptionInfo(**account.snapshot)
            async with self._provider() as client:
                records = await self.current_subscriptions(client, account.customer_id)
                if len(records) == 1:
                    return await self._save_subscription(account, client, records[0])
                # Multiple active subscriptions cannot be represented as one paid tier.
                result = (
                    SubscriptionInfo(
                        plan="unknown", status="reconciliation_required", has_subscription=True
                    )
                    if records
                    else SubscriptionInfo(plan="free", status="none")
                )
                account.save(asdict(result), None)
                return result

    async def _save_subscription(
        self, account: LockedSubscription, client: PaymentSession, record: PaymentRecord
    ) -> SubscriptionInfo:
        BillingPolicy.check_owner(record, account.customer_id, self._payments.livemode)
        state = await self._subscription_state(client, record)
        snapshot = asdict(state)
        account.save(snapshot, record.id)
        return SubscriptionInfo(**snapshot)

    async def _subscription_state(
        self, client: PaymentSession, record: PaymentRecord
    ) -> Subscription:
        payment_url = None
        if record.get("pending_update") and record.get("latest_invoice"):
            invoice = await client.get_invoice(record.latest_invoice)
            BillingPolicy.check_owner(invoice, record.customer, self._payments.livemode)
            payment_url = BillingPolicy.payment_url(invoice.get("hosted_invoice_url"))
        schedule = await client.get_schedule(record.schedule) if record.get("schedule") else None
        return Subscription.from_provider(
            record,
            mapped=self._payments.known_prices(),
            enabled=self._payments.enabled,
            schedule=schedule,
            payment_url=payment_url,
        )

    async def _price_id(self, client: PaymentSession, plan: str, currency: str | None) -> str:
        if not currency:
            raise PlanUnavailable()
        price_id = self._payments.price_ids().get((plan, currency))
        if not price_id:
            raise PlanUnavailable()
        await self.price(client, plan, currency, price_id)
        return price_id

    async def create_checkout(self, user_id: int, plan: str, currency: str) -> HostedSetup:
        async with self._provider() as client:
            price_id = await self._price_id(client, plan, currency)
            customer_id = await self.customer_id(client, user_id)
            reservation = await self._repository.reserve_checkout(
                user_id, self._payments.livemode, price_id
            )
            # Read after reservation to catch completed attempts that just expired.
            if await self.current_subscriptions(client, customer_id):
                raise CheckoutConflict()
            expires_at = reservation.checked_expiry(price_id, datetime.now(UTC))
            session = await client.create_checkout_session(
                params={
                    "mode": "subscription",
                    "customer": customer_id,
                    "client_reference_id": str(user_id),
                    "line_items": [{"price": price_id, "quantity": 1}],
                    "payment_method_types": ["card", "link"],
                    **self._payments.checkout_urls(),
                    "expires_at": expires_at,
                    "subscription_data": {"metadata": {"user_id": str(user_id)}},
                },
                idempotency_key=f"billing-checkout:{customer_id}:{reservation.creation_key}",
            )
            BillingPolicy.check_checkout(session)
            return HostedSetup(id=session.id, url=session.url)

    async def checkout_status(self, user_id: int, session_id: str) -> CheckoutStatus:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                raise SessionNotFound()
            session = await client.get_checkout_session(
                session_id, params={"expand": ["subscription"]}
            )
            paid = BillingPolicy.checkout_paid(session, user_id, row.customer_id, row.livemode)
            if session.status == "complete":
                await self.sync_subscription(user_id)
            return CheckoutStatus(id=session.id, status=session.status, paid=paid)

    async def change_subscription(
        self, user_id: int, plan: str, expected_version: str, request_id: str
    ) -> SubscriptionInfo:
        try:
            async with (
                self._provider() as client,
                self._repository.subscription_lock(user_id, self._payments.livemode) as account,
            ):
                if account is None:
                    raise SessionNotFound()
                records = await self.current_subscriptions(client, account.customer_id)
                if len(records) != 1:
                    raise ChangeConflict()
                record = records[0]
                BillingPolicy.check_owner(record, account.customer_id, self._payments.livemode)
                updated = await self._change_plan(
                    client, record, plan, expected_version, request_id
                )
                return await self._save_subscription(account, client, updated)
        except ChangeConflict:
            # Refresh only after the failed change has released the row lock.
            await self.sync_subscription(user_id)
            raise

    async def _change_plan(
        self,
        client: PaymentSession,
        subscription: PaymentRecord,
        plan: str,
        expected_version: str,
        request_id: str,
    ) -> PaymentRecord:
        current = await self._subscription_state(client, subscription)
        prefix = f"billing-change:{subscription.id}:{request_id}"
        schedule_id = subscription.get("schedule")
        if schedule_id and not current.can_manage and plan in BillingPolicy.PAID_PLANS:
            current = await self._recover_schedule(client, subscription, expected_version, prefix)
        target = current.change_target(plan, expected_version, datetime.now(UTC))
        if target in ("free", "keep"):
            await self._set_cancellation(client, subscription, target, prefix)
        else:
            price_id = await self._price_id(client, target, current.currency)
            if BillingPolicy.is_upgrade(current.plan, target):
                return await self._upgrade(client, subscription, price_id, prefix)
            await self._schedule_change(client, subscription, current, target, price_id, prefix)
        return await client.get_subscription(subscription.id)

    async def _recover_schedule(
        self,
        client: PaymentSession,
        subscription: PaymentRecord,
        expected_version: str,
        prefix: str,
    ) -> Subscription:
        schedule = await client.get_schedule(subscription.schedule)
        if not BillingPolicy.can_recover_schedule(schedule, subscription):
            raise ChangeConflict()
        original = PaymentRecord(subscription, schedule=None)
        state = await self._subscription_state(client, original)
        if not state.can_manage or state.change_version != expected_version:
            raise ChangeConflict()
        # Replay only the original create key before continuing the second step.
        created = await client.create_schedule(
            params={"from_subscription": subscription.id}, idempotency_key=prefix + ":create"
        )
        if created.id != subscription.schedule or created.customer != subscription.customer:
            raise ChangeConflict()
        return state

    async def _set_cancellation(
        self, client: PaymentSession, subscription: PaymentRecord, target: str, prefix: str
    ) -> None:
        schedule_id = subscription.get("schedule")
        if schedule_id:
            await client.release_schedule(
                schedule_id,
                params={"preserve_cancel_date": False},
                idempotency_key=prefix + ":release",
            )
        await client.update_subscription(
            subscription.id,
            params={"cancel_at_period_end": target == "free", "proration_behavior": "none"},
            idempotency_key=prefix + ":cancel",
        )

    async def _upgrade(
        self, client: PaymentSession, subscription: PaymentRecord, price_id: str, prefix: str
    ) -> PaymentRecord:
        schedule_id = subscription.get("schedule")
        if schedule_id:
            await client.release_schedule(
                schedule_id,
                params={"preserve_cancel_date": True},
                idempotency_key=prefix + ":release-upgrade",
            )
        item = subscription["items"].data[0]
        return await client.update_subscription(
            subscription.id,
            params={
                "items": [{"id": item.id, "price": price_id, "quantity": 1}],
                "payment_behavior": "pending_if_incomplete",
                "proration_behavior": "always_invoice",
                "cancel_at_period_end": False,
            },
            idempotency_key=prefix + ":upgrade",
        )

    async def _schedule_change(
        self,
        client: PaymentSession,
        subscription: PaymentRecord,
        current: Subscription,
        target: str,
        price_id: str,
        prefix: str,
    ) -> None:
        schedule_id = subscription.get("schedule")
        if subscription.cancel_at_period_end:
            await client.update_subscription(
                subscription.id,
                params={"cancel_at_period_end": False, "proration_behavior": "none"},
                idempotency_key=prefix + ":resume",
            )
        if not schedule_id:
            schedule = await client.create_schedule(
                params={"from_subscription": subscription.id},
                idempotency_key=prefix + ":create",
            )
            schedule_id = schedule.id
        else:
            schedule = await client.get_schedule(schedule_id)
        item = subscription["items"].data[0]
        await client.update_schedule(
            schedule_id,
            params={
                "end_behavior": "release",
                "proration_behavior": "none",
                "metadata": {"b4a_managed": "period_end_v1"},
                "phases": [
                    {
                        "start_date": schedule.current_phase.start_date,
                        "end_date": current.current_period_end,
                        "items": [{"price": item.price.id, "quantity": 1}],
                        "proration_behavior": "none",
                    },
                    {
                        "start_date": current.current_period_end,
                        "duration": {
                            "interval": "month" if target.endswith("monthly") else "year",
                            "interval_count": 1,
                        },
                        "items": [{"price": price_id, "quantity": 1}],
                        "proration_behavior": "none",
                        "billing_cycle_anchor": "phase_start",
                    },
                ],
            },
            idempotency_key=prefix + ":update",
        )

    @staticmethod
    def _invoice_summary(item: PaymentRecord) -> InvoiceSummary:
        return InvoiceSummary(
            id=item.id,
            number=item.number,
            created=item.created,
            status=item.status or "draft",
            amount=item.amount_paid if item.status == "paid" else item.amount_due,
            currency=item.currency,
            url=item.hosted_invoice_url,
        )

    async def list_invoices(
        self, user_id: int, limit: int, starting_after: str | None
    ) -> InvoicePage:
        async with self._provider() as client:
            owner = await self._repository.get(user_id, self._payments.livemode)
            if not owner or not owner.customer_id:
                return InvoicePage(items=(), has_more=False)
            params = {"customer": owner.customer_id, "limit": limit}
            if starting_after:
                cursor = await client.get_invoice(starting_after)
                BillingPolicy.check_owner(cursor, owner.customer_id, owner.livemode)
                params["starting_after"] = starting_after
            page = await client.list_invoices(params=params)
            for item in page.data:
                BillingPolicy.check_owner(item, owner.customer_id, owner.livemode)
            return InvoicePage(
                items=tuple(self._invoice_summary(item) for item in page.data),
                has_more=page.has_more,
                next_cursor=page.data[-1].id if page.has_more and page.data else None,
            )

    async def invoice_detail(self, user_id: int, invoice_id: str) -> InvoiceDetail:
        async with self._provider() as client:
            owner = await self._repository.get(user_id, self._payments.livemode)
            if not owner or not owner.customer_id:
                raise SessionNotFound()
            item = await client.get_invoice(invoice_id)
            BillingPolicy.check_owner(item, owner.customer_id, owner.livemode)
            return InvoiceDetail(
                **asdict(self._invoice_summary(item)),
                subtotal=item.subtotal,
                total=item.total,
                amount_paid=item.amount_paid,
                amount_due=item.amount_due,
                pdf_url=item.invoice_pdf,
                lines=tuple(
                    InvoiceLine(
                        description=line.description or "",
                        amount=line.amount,
                        quantity=line.quantity,
                    )
                    for line in item.lines.data
                ),
                lines_has_more=item.lines.has_more,
            )

    async def portal_configuration_id(self, client: PaymentSession) -> str:
        portal_id = self._payments.portal_id
        if not portal_id:
            raise PlanUnavailable()
        config = await client.get_portal_configuration(portal_id)
        BillingPolicy.check_portal(config, portal_id, self._payments.livemode)
        return config.id

    async def create_portal_session(self, user_id: int, request_id: str, flow: str) -> HostedSetup:
        if not self._payments.portal_id:
            raise PlanUnavailable()
        async with self._provider() as client:
            configuration_id = await self.portal_configuration_id(client)
            customer_id = await self.customer_id(client, user_id)
            return_url = BillingPolicy.portal_return_url(self._payments.setup_cancel_url)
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
            session = await client.create_portal_session(
                params=params,
                idempotency_key=f"billing-portal:{customer_id}:{request_id}",
            )
            return HostedSetup(id=session.id, url=session.url)
