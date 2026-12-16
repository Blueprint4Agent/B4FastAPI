from dataclasses import asdict
from datetime import UTC, datetime

from app.modules.billing.common.access import current_subscriptions, payment_session, price_id_for
from app.modules.billing.common.domain.entity import PaymentRecord
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.domain.provider import PaymentProvider, PaymentSession
from app.modules.billing.common.exceptions import BillingDisabled, SessionNotFound
from app.modules.billing.common.repository import CustomerRepository
from app.modules.billing.subscription.domain.policy import SubscriptionPolicy
from app.modules.billing.subscription.exceptions import ChangeConflict

from .domain.subscription import Subscription
from .interface import BillingSubscriptionModule, SubscriptionInfo
from .repository import LockedSubscription, SubscriptionRepository


class BillingSubscriptionModuleImpl(BillingSubscriptionModule):
    def __init__(
        self,
        customers: CustomerRepository,
        repository: SubscriptionRepository,
        payments: PaymentProvider,
    ):
        self._customers = customers
        self._payments = payments
        self._repository = repository

    async def subscription(self, user_id: int) -> SubscriptionInfo:
        if not self._payments.enabled:
            raise BillingDisabled()
        row = await self._customers.get(user_id, self._payments.livemode)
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
            cutoff=datetime.now(UTC) - SubscriptionPolicy.RECONCILIATION_AGE,
            limit=SubscriptionPolicy.RECONCILIATION_LIMIT,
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
            async with payment_session(self._payments) as client:
                records = await current_subscriptions(client, account.customer_id)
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
            payment_url = SubscriptionPolicy.payment_url(invoice.get("hosted_invoice_url"))
        schedule = await client.get_schedule(record.schedule) if record.get("schedule") else None
        return Subscription.from_provider(
            record,
            mapped=self._payments.known_prices(),
            enabled=self._payments.enabled,
            schedule=schedule,
            payment_url=payment_url,
        )

    async def change_subscription(
        self, user_id: int, plan: str, expected_version: str, request_id: str
    ) -> SubscriptionInfo:
        try:
            async with (
                payment_session(self._payments) as client,
                self._repository.subscription_lock(user_id, self._payments.livemode) as account,
            ):
                if account is None:
                    raise SessionNotFound()
                records = await current_subscriptions(client, account.customer_id)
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
        if schedule_id and not current.can_manage and plan in SubscriptionPolicy.PAID_PLANS:
            current = await self._recover_schedule(client, subscription, expected_version, prefix)
        target = current.change_target(plan, expected_version, datetime.now(UTC))
        if target in ("free", "keep"):
            await self._set_cancellation(client, subscription, target, prefix)
        else:
            price_id = await price_id_for(self._payments, client, target, current.currency)
            if SubscriptionPolicy.is_upgrade(current.plan, target):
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
        if not SubscriptionPolicy.can_recover_schedule(schedule, subscription):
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
