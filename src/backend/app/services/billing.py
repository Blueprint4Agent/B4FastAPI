"""Subscription, invoice, portal and startup operations awaiting migration."""

import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.bindings.billing import billing, payments
from app.core.error.billing_exception import BillingErrorCode, BillingException
from app.core.observability.logging import get_logger
from app.core.observability.service import observe_service
from app.models.billing import (
    BillingChangeForm,
    BillingCheckoutForm,
    BillingCheckouts,
    BillingCheckoutStatusResponse,
    BillingCustomers,
    BillingInvoiceDetail,
    BillingInvoiceLine,
    BillingInvoiceResponse,
    BillingInvoicesResponse,
    BillingPortalForm,
    BillingSubscriptionResponse,
)
from app.modules.billing.domain.entity import PaymentRecord
from app.modules.billing.domain.provider import PaymentSession
from app.modules.billing.exceptions import AuthenticationRejected, BillingError, PermissionDenied
from app.usecases.contracts.billing_account import BillingSetupResponse
from app.utils.billing import subscription_price_id

logger = get_logger("app.service.billing")


class BillingService:
    async def confirmed_notification_plan(
        self,
        *,
        customer_id: str,
        subscription_id: str,
        livemode: bool,
        expected_price_id: str,
        reject_pending_update: bool = False,
    ) -> str | None:
        """Return a plan label only when current provider state confirms the event."""
        async with self._provider() as client:
            subscription = await client.get_subscription(subscription_id)
        if (
            subscription.get("customer") != customer_id
            or subscription.get("status") != "active"
            or subscription.get("livemode") != livemode
            or not expected_price_id
            or subscription_price_id(subscription) != expected_price_id
            or (reject_pending_update and subscription.get("pending_update"))
        ):
            return None
        known = payments.known_prices().get(expected_price_id)
        return ("Pro" if known[0].startswith("pro_") else "Plus") if known else None

    async def has_current_subscription(self, customer_id: str) -> bool:
        """Prevent an obsolete cancellation event from advertising a Free plan."""
        async with self._provider() as client:
            return bool(await billing.current_subscriptions(client, customer_id))

    async def notification_language(self, *, customer_id: str, livemode: bool) -> str:
        """Resolve the verified billing customer's supported notification locale."""
        async with self._provider() as client:
            recipient = await client.get_customer(customer_id)
        if recipient.id != customer_id or recipient.livemode != livemode:
            raise BillingException(BillingErrorCode.BILLING_WEBHOOK_INVALID)
        locales = getattr(recipient, "preferred_locales", []) or []
        return next(
            (
                locale.split("-")[0].lower()
                for locale in locales
                if isinstance(locale, str) and locale.split("-")[0].lower() in ("ko", "en")
            ),
            "en",
        )

    async def check_connection(self) -> None:
        """Check API authentication without creating a billing resource."""
        async with self._provider() as client:
            await client.list_checkout_sessions(params={"limit": 1})

    async def initialize(self) -> None:
        if not payments.enabled:
            logger.info("Stripe integration is disabled.")
            return
        errors = payments.configuration_errors()
        if errors:
            raise RuntimeError("Invalid Stripe configuration: " + " ".join(errors))
        mode = "live" if payments.livemode else "test"
        logger.info("Stripe startup verification started (mode=%s).", mode)
        try:
            async with self._provider(startup=True) as client:
                # Authenticate against the API this integration actually uses.
                # Read at most one entry; never create resources or log its contents.
                await client.list_checkout_sessions(params={"limit": 1})
                if payments.portal_id:
                    await self._portal_configuration(client)
                if payments.enabled:
                    for (plan, currency), price_id in payments.price_ids().items():
                        await billing.price(client, plan, currency, price_id)
        except AuthenticationRejected:
            raise RuntimeError(
                "Stripe startup verification failed: authentication rejected. "
                "Check STRIPE_SECRET_KEY."
            ) from None
        except PermissionDenied:
            raise RuntimeError(
                "Stripe startup verification failed: Billing read permission denied. "
                "Check the Stripe API key permissions."
            ) from None
        except BillingException as error:
            if error.code == BillingErrorCode.BILLING_PLAN_UNAVAILABLE.code:
                raise RuntimeError(
                    "Stripe startup verification failed: configured billing resources do not match the required plan, currency, portal policy or mode."
                ) from None
            raise RuntimeError(
                "Stripe startup verification failed: Billing API request failed or timed out. "
                "Check network connectivity, Stripe availability and API key permissions."
            ) from None
        logger.info("Stripe startup verification succeeded (mode=%s).", mode)

    @asynccontextmanager
    async def _provider(self, *, startup: bool = False) -> AsyncIterator[PaymentSession]:
        if not billing.config().enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        try:
            async with payments.session() as session:
                yield session
        except BillingError as exc:
            if startup and isinstance(exc, (AuthenticationRejected, PermissionDenied)):
                raise
            raise BillingException(BillingErrorCode[exc.code]) from None

    def _subscription_response(self, subscription: PaymentRecord) -> BillingSubscriptionResponse:
        items = subscription["items"].data
        mapped = payments.known_prices()
        match = mapped.get(items[0].price.id) if len(items) == 1 else None
        return BillingSubscriptionResponse(
            plan=match[0] if match else "unknown",
            status=subscription.status,
            currency=subscription.currency,
            current_period_end=getattr(items[0], "current_period_end", None)
            if len(items) == 1
            else None,
            cancel_at_period_end=subscription.cancel_at_period_end,
            has_subscription=True,
        )

    async def sync_subscription(
        self, user_id: int, *, only_missing: bool = False
    ) -> BillingSubscriptionResponse:
        if not payments.enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        async with BillingCustomers.locked(user_id, payments.livemode) as row:
            if row is None or row.stripe_customer_id is None:
                return BillingSubscriptionResponse(plan="free", status="none")
            if only_missing and row.subscription_snapshot is not None:
                return BillingSubscriptionResponse.model_validate(row.subscription_snapshot)
            async with self._provider() as client:
                subscriptions = await billing.current_subscriptions(client, row.stripe_customer_id)
                if len(subscriptions) > 1:
                    # Persist uncertainty rather than continuing to advertise an old tier.
                    snapshot = BillingSubscriptionResponse(
                        plan="unknown", status="reconciliation_required", has_subscription=True
                    )
                else:
                    snapshot = (
                        await self._managed_response(client, subscriptions[0])
                        if subscriptions
                        else BillingSubscriptionResponse(plan="free", status="none")
                    )
                return BillingCustomers.save_subscription_snapshot(
                    row, snapshot, subscriptions[0].id if len(subscriptions) == 1 else None
                )

    @observe_service("billing.subscription")
    async def subscription(self, user_id: int) -> BillingSubscriptionResponse:
        if not payments.enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        row = await BillingCustomers.get(user_id, payments.livemode)
        if row is None or row.stripe_customer_id is None:
            return BillingSubscriptionResponse(plan="free", status="none")
        if row.subscription_snapshot is not None:
            return BillingSubscriptionResponse.model_validate(row.subscription_snapshot)
        # Existing installations backfill a customer's snapshot once, under a DB lock.
        return await self.sync_subscription(user_id, only_missing=True)

    @observe_service("billing.create_checkout")
    async def create_checkout(
        self, user_id: int, form: BillingCheckoutForm
    ) -> BillingSetupResponse:
        if not payments.enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        async with self._provider() as client:
            price_id = payments.price_ids().get((form.plan, form.currency))
            if not price_id:
                raise BillingException(BillingErrorCode.BILLING_PLAN_UNAVAILABLE)
            await billing.price(client, form.plan, form.currency, price_id)
            customer_id = await billing.customer_id(client, user_id)
            reservation = await BillingCheckouts.reserve(user_id, payments.livemode, price_id)
            # This read follows reservation so a just-completed expired attempt is observed.
            if await billing.current_subscriptions(client, customer_id):
                raise BillingException(BillingErrorCode.BILLING_CHECKOUT_CONFLICT)
            expires_at = int(reservation.expires_at.replace(tzinfo=UTC).timestamp())
            if (
                reservation.price_id != price_id
                or expires_at - int(datetime.now(UTC).timestamp()) < 31 * 60
            ):
                # Never change the parameters of an ambiguous reserved attempt or extend it.
                raise BillingException(BillingErrorCode.BILLING_CHECKOUT_CONFLICT)
            session = await client.create_checkout_session(
                params={
                    "mode": "subscription",
                    "customer": customer_id,
                    "client_reference_id": str(user_id),
                    "line_items": [{"price": price_id, "quantity": 1}],
                    "payment_method_types": ["card", "link"],
                    **payments.checkout_urls(),
                    "expires_at": expires_at,
                    "subscription_data": {"metadata": {"user_id": str(user_id)}},
                },
                idempotency_key=f"billing-checkout:{customer_id}:{reservation.creation_key}",
            )
            if session.status != "open" or not session.url:
                raise BillingException(BillingErrorCode.BILLING_CHECKOUT_CONFLICT)
            return BillingSetupResponse(id=session.id, url=session.url)

    @observe_service("billing.checkout_status")
    async def checkout_status(self, user_id: int, session_id: str) -> BillingCheckoutStatusResponse:
        if not payments.enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        async with self._provider() as client:
            row = await BillingCustomers.get(user_id, payments.livemode)
            if row is None or row.stripe_customer_id is None:
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            session = await client.get_checkout_session(
                session_id, params={"expand": ["subscription"]}
            )
            if (
                session.mode != "subscription"
                or session.customer != row.stripe_customer_id
                or session.client_reference_id != str(user_id)
                or session.livemode != row.livemode
            ):
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            subscription = session.subscription
            paid = bool(
                session.status == "complete"
                and session.payment_status == "paid"
                and subscription
                and not isinstance(subscription, str)
                and subscription.customer == row.stripe_customer_id
                and getattr(subscription, "livemode", None) == row.livemode
                and subscription.status == "active"
            )
            if session.status == "complete":
                await self.sync_subscription(user_id)
            return BillingCheckoutStatusResponse(id=session.id, status=session.status, paid=paid)

    async def _managed_response(
        self, client: PaymentSession, subscription: PaymentRecord
    ) -> BillingSubscriptionResponse:
        result = self._subscription_response(subscription)
        pending_update = getattr(subscription, "pending_update", None)
        result.payment_required = bool(pending_update)
        if pending_update:
            invoice_id = getattr(subscription, "latest_invoice", None)
            if invoice_id:
                invoice = await client.get_invoice(invoice_id)
                if (
                    invoice.customer != subscription.customer
                    or invoice.livemode != payments.livemode
                ):
                    raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
                url = getattr(invoice, "hosted_invoice_url", None)
                parsed = urlsplit(url) if url else None
                if (
                    parsed
                    and parsed.scheme == "https"
                    and parsed.hostname in ("invoice.stripe.com", "pay.stripe.com")
                    and not parsed.username
                    and not parsed.password
                    and not parsed.port
                ):
                    result.payment_url = url
        item = subscription["items"].data[0] if len(subscription["items"].data) == 1 else None
        schedule_id = getattr(subscription, "schedule", None)
        schedule = await client.get_schedule(schedule_id) if schedule_id else None
        owned = not schedule or (
            getattr(schedule.metadata, "b4a_managed", None) == "period_end_v1"
            and schedule.customer == subscription.customer
        )
        result.can_manage = bool(
            payments.enabled
            and subscription.status == "active"
            and not pending_update
            and result.plan in ("monthly", "annual", "pro_monthly", "pro_annual")
            and result.current_period_end
            and item
            and getattr(item, "quantity", 1) == 1
            and getattr(subscription, "collection_method", "charge_automatically")
            == "charge_automatically"
            and not getattr(subscription, "discounts", [])
            and not getattr(subscription, "default_tax_rates", [])
            and not getattr(item, "discounts", [])
            and not getattr(item, "tax_rates", [])
            and not getattr(subscription, "trial_end", None)
            and not getattr(subscription, "pause_collection", None)
            and not getattr(subscription, "transfer_data", None)
            and owned
        )
        if subscription.cancel_at_period_end:
            result.pending_plan = "free"
            result.pending_effective_at = result.current_period_end
        future = []
        if schedule:
            future = (
                [
                    phase
                    for phase in schedule.phases
                    if phase.start_date >= result.current_period_end
                ]
                if result.current_period_end
                else []
            )
            if owned and future:
                phase = future[0]
                price = phase["items"][0].price if len(phase["items"]) == 1 else None
                mapped = payments.known_prices()
                match = mapped.get(price if isinstance(price, str) else getattr(price, "id", None))
                if match:
                    result.pending_plan = match[0]
                    result.pending_effective_at = phase.start_date
                else:
                    result.can_manage = False
        result.change_version = hashlib.sha256(
            json.dumps(
                {
                    "id": subscription.id,
                    "plan": result.plan,
                    "currency": result.currency,
                    "status": result.status,
                    "end": result.current_period_end,
                    "cancel": subscription.cancel_at_period_end,
                    "schedule": schedule_id,
                    "future": [dict(phase) for phase in future],
                    "pending_update_expires_at": getattr(pending_update, "expires_at", None),
                },
                sort_keys=True,
            ).encode()
        ).hexdigest()
        return result

    @observe_service("billing.change_subscription")
    async def change_subscription(
        self, user_id: int, form: BillingChangeForm
    ) -> BillingSubscriptionResponse:
        try:
            return await self._change_subscription(user_id, form)
        except BillingException as exc:
            if exc.code == BillingErrorCode.BILLING_CHANGE_CONFLICT.code:
                # Refresh after the failed mutation releases its customer lock.
                # The user can then explicitly reload the current version and retry.
                await self.sync_subscription(user_id)
            raise

    async def _change_subscription(
        self, user_id: int, form: BillingChangeForm
    ) -> BillingSubscriptionResponse:
        if not payments.enabled:
            raise BillingException(BillingErrorCode.BILLING_DISABLED)
        async with (
            self._provider() as client,
            BillingCustomers.locked(user_id, payments.livemode) as row,
        ):
            if row is None or not row.stripe_customer_id:
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            subscriptions = await billing.current_subscriptions(client, row.stripe_customer_id)
            if len(subscriptions) != 1:
                raise BillingException(BillingErrorCode.BILLING_CHANGE_CONFLICT)
            subscription = subscriptions[0]
            current = await self._managed_response(client, subscription)
            prefix = f"billing-change:{subscription.id}:{form.request_id}"
            schedule_id = getattr(subscription, "schedule", None)
            if (
                schedule_id
                and not current.can_manage
                and form.plan in ("monthly", "annual", "pro_monthly", "pro_annual")
            ):
                schedule = await client.get_schedule(schedule_id)
                # Recover only the exact creation request Stripe has already accepted.
                # An unrelated request key cannot create a second schedule on this subscription.
                snapshot = dict(subscription)
                snapshot["schedule"] = None
                original = PaymentRecord(snapshot)
                original_state = await self._managed_response(client, original)
                phases = list(schedule.phases)
                unchanged = len(phases) <= 1 and not schedule.get("metadata", {})
                if phases:
                    phase_items = phases[0]["items"]
                    unchanged = (
                        unchanged
                        and len(phase_items) == 1
                        and phase_items[0].price == subscription["items"].data[0].price.id
                        and getattr(phase_items[0], "quantity", 1) == 1
                    )
                if (
                    unchanged
                    and original_state.can_manage
                    and original_state.change_version == form.expected_version
                ):
                    created = await client.create_schedule(
                        params={"from_subscription": subscription.id},
                        idempotency_key=prefix + ":create",
                    )
                    if created.id == schedule_id and created.customer == subscription.customer:
                        current = original_state
            if (
                not current.can_manage
                or current.change_version != form.expected_version
                or (
                    form.plan in ("monthly", "annual", "pro_monthly", "pro_annual")
                    and current.current_period_end <= int(datetime.now(UTC).timestamp()) + 60
                )
            ):
                raise BillingException(BillingErrorCode.BILLING_CHANGE_CONFLICT)
            if subscription.customer != row.stripe_customer_id:
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            target = form.plan
            if target == current.plan:
                target = "keep"
            prefix = f"billing-change:{subscription.id}:{form.request_id}"
            schedule_id = getattr(subscription, "schedule", None)
            if target in ("free", "keep"):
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
            else:
                price_id = payments.price_ids().get((target, current.currency))
                if not price_id:
                    raise BillingException(BillingErrorCode.BILLING_PLAN_UNAVAILABLE)
                await billing.price(client, target, current.currency, price_id)
                # A higher tier is available only after Stripe collects the prorated charge.
                upgrading = target.startswith("pro_") and current.plan in ("monthly", "annual")
                if upgrading:
                    if schedule_id:
                        await client.release_schedule(
                            schedule_id,
                            params={"preserve_cancel_date": True},
                            idempotency_key=prefix + ":release-upgrade",
                        )
                    item = subscription["items"].data[0]
                    updated = await client.update_subscription(
                        subscription.id,
                        params={
                            "items": [{"id": item.id, "price": price_id, "quantity": 1}],
                            "payment_behavior": "pending_if_incomplete",
                            "proration_behavior": "always_invoice",
                            "cancel_at_period_end": False,
                        },
                        idempotency_key=prefix + ":upgrade",
                    )
                    return BillingCustomers.save_subscription_snapshot(
                        row, await self._managed_response(client, updated), updated.id
                    )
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
            updated = await client.get_subscription(subscription.id)
            return BillingCustomers.save_subscription_snapshot(
                row, await self._managed_response(client, updated), updated.id
            )

    @staticmethod
    def _invoice_summary(item) -> BillingInvoiceResponse:
        return BillingInvoiceResponse(
            id=item.id,
            number=item.number,
            created=item.created,
            status=item.status or "draft",
            amount=item.amount_paid if item.status == "paid" else item.amount_due,
            currency=item.currency,
            url=item.hosted_invoice_url,
        )

    @observe_service("billing.invoices")
    async def invoices(
        self, user_id: int, limit: int = 4, starting_after: str | None = None
    ) -> BillingInvoicesResponse:
        async with self._provider() as client:
            row = await BillingCustomers.get(user_id, payments.livemode)
            if not row or not row.stripe_customer_id:
                return BillingInvoicesResponse(items=[], has_more=False)
            params = {"customer": row.stripe_customer_id, "limit": limit}
            if starting_after:
                cursor = await client.get_invoice(starting_after)
                if (
                    cursor.customer != row.stripe_customer_id
                    or cursor.livemode != payments.livemode
                ):
                    raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
                params["starting_after"] = starting_after
            invoices = await client.list_invoices(params=params)
            return BillingInvoicesResponse(
                items=[self._invoice_summary(item) for item in invoices.data],
                has_more=invoices.has_more,
                next_cursor=invoices.data[-1].id if invoices.has_more and invoices.data else None,
            )

    @observe_service("billing.invoice_detail")
    async def invoice_detail(self, user_id: int, invoice_id: str) -> BillingInvoiceDetail:
        async with self._provider() as client:
            row = await BillingCustomers.get(user_id, payments.livemode)
            if not row or not row.stripe_customer_id:
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            item = await client.get_invoice(invoice_id)
            if item.customer != row.stripe_customer_id or item.livemode != payments.livemode:
                raise BillingException(BillingErrorCode.BILLING_NOT_FOUND)
            return BillingInvoiceDetail(
                **self._invoice_summary(item).model_dump(),
                subtotal=item.subtotal,
                total=item.total,
                amount_paid=item.amount_paid,
                amount_due=item.amount_due,
                pdf_url=item.invoice_pdf,
                lines=[
                    BillingInvoiceLine(
                        description=line.description or "",
                        amount=line.amount,
                        quantity=line.quantity,
                    )
                    for line in item.lines.data
                ],
                lines_has_more=item.lines.has_more,
            )

    @observe_service("billing.portal")
    async def portal(self, user_id: int, form: BillingPortalForm) -> BillingSetupResponse:
        if not payments.portal_id:
            raise BillingException(BillingErrorCode.BILLING_PLAN_UNAVAILABLE)
        async with self._provider() as client:
            # Restrict portal editing to profile/cards/invoices; plan policy stays in this service.
            config = await self._portal_configuration(client)
            customer_id = await billing.customer_id(client, user_id)
            parts = urlsplit(payments.setup_cancel_url)
            query = [
                (k, v)
                for k, v in parse_qsl(parts.query)
                if k not in ("billing_setup", "billing_checkout", "section")
            ]
            query.append(("section", "billing"))
            return_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
            params = {"customer": customer_id, "configuration": config.id, "return_url": return_url}
            if form.flow == "payment_method_update":
                params["flow_data"] = {
                    "type": form.flow,
                    "after_completion": {
                        "type": "redirect",
                        "redirect": {"return_url": return_url},
                    },
                }
            session = await client.create_portal_session(
                params=params,
                idempotency_key=f"billing-portal:{customer_id}:{form.request_id}",
            )
            return BillingSetupResponse(id=session.id, url=session.url)

    async def _portal_configuration(self, client: PaymentSession):
        config = await client.get_portal_configuration(payments.portal_id)
        features = config.features
        if (
            not config.active
            or config.livemode != payments.livemode
            or features.subscription_cancel.enabled
            or features.subscription_update.enabled
            or not features.customer_update.enabled
            or not features.payment_method_update.enabled
            or not features.invoice_history.enabled
            or not {"email", "name", "address"}.issubset(features.customer_update.allowed_updates)
        ):
            raise BillingException(BillingErrorCode.BILLING_PLAN_UNAVAILABLE)
        return config
