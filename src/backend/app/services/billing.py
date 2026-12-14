"""Provider health and startup operations awaiting migration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.bindings.billing import billing, payments
from app.core.error.billing_exception import BillingErrorCode, BillingException
from app.core.observability.logging import get_logger
from app.modules.billing.domain.provider import PaymentSession
from app.modules.billing.exceptions import AuthenticationRejected, BillingError, PermissionDenied

logger = get_logger("app.service.billing")


class BillingService:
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
