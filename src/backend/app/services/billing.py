"""Provider health, startup and webhook operations awaiting migration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.bindings.billing import billing, payments
from app.core.error.billing_exception import BillingErrorCode, BillingException
from app.core.observability.logging import get_logger
from app.modules.billing.domain.provider import PaymentSession
from app.modules.billing.exceptions import AuthenticationRejected, BillingError, PermissionDenied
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
                    await billing.portal_configuration_id(client)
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
