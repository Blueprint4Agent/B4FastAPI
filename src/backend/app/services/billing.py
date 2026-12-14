"""Invoice, portal and startup operations awaiting migration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.bindings.billing import billing, payments
from app.core.error.billing_exception import BillingErrorCode, BillingException
from app.core.observability.logging import get_logger
from app.core.observability.service import observe_service
from app.models.billing import (
    BillingCustomers,
    BillingInvoiceDetail,
    BillingInvoiceLine,
    BillingInvoiceResponse,
    BillingInvoicesResponse,
    BillingPortalForm,
)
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
