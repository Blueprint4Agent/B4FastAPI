import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import stripe

from app.config.runtime import billing_config
from app.core.observability.logging import get_logger

from ..domain.provider import PaymentProvider
from ..exceptions import (
    AuthenticationRejected,
    BillingError,
    PermissionDenied,
    PlanUnavailable,
    ProviderUnavailable,
)
from .session import StripeSession

logger = get_logger(__name__)


class StripeProvider(PaymentProvider):
    def __init__(self):
        self._config = billing_config

    @property
    def enabled(self) -> bool:
        return self._config.STRIPE_ENABLED

    @property
    def livemode(self) -> bool:
        return self._config.STRIPE_SECRET_KEY.strip().startswith(("sk_live_", "rk_live_"))

    @property
    def publishable_key(self) -> str | None:
        key = self._config.STRIPE_PUBLISHABLE_KEY.strip()
        prefix = "pk_live_" if self.livemode else "pk_test_"
        return key if key.startswith(prefix) else None

    @property
    def portal_id(self) -> str:
        return self._config.STRIPE_PORTAL_CONFIGURATION_ID

    @property
    def setup_cancel_url(self) -> str:
        return self._config.STRIPE_SETUP_CANCEL_URL

    def setup_urls(self) -> dict[str, str]:
        return {
            "success_url": self._config.STRIPE_SETUP_SUCCESS_URL,
            "cancel_url": self.setup_cancel_url,
        }

    def checkout_urls(self) -> dict[str, str]:
        return {
            "success_url": self._config.STRIPE_CHECKOUT_SUCCESS_URL,
            "cancel_url": self._config.STRIPE_CHECKOUT_CANCEL_URL,
        }

    @asynccontextmanager
    async def startup_session(self) -> AsyncIterator[StripeSession | None]:
        if not self.enabled:
            logger.info("Stripe integration is disabled.")
            yield None
            return
        errors = self.configuration_errors()
        if errors:
            raise RuntimeError("Invalid Stripe configuration: " + " ".join(errors))
        mode = "live" if self.livemode else "test"
        logger.info("Stripe startup verification started (mode=%s).", mode)
        try:
            async with self.session() as client:
                yield client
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
        except PlanUnavailable:
            raise RuntimeError(
                "Stripe startup verification failed: configured billing resources do not match "
                "the required plan, currency, portal policy or mode."
            ) from None
        except BillingError:
            raise RuntimeError(
                "Stripe startup verification failed: Billing API request failed or timed out. "
                "Check network connectivity, Stripe availability and API key permissions."
            ) from None
        logger.info("Stripe startup verification succeeded (mode=%s).", mode)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[StripeSession]:
        http = stripe.HTTPXClient(timeout=5)
        try:
            client = stripe.StripeClient(
                self._config.STRIPE_SECRET_KEY.strip(), http_client=http, max_network_retries=1
            )
            async with asyncio.timeout(20):
                yield StripeSession(client)
        except stripe.AuthenticationError:
            raise AuthenticationRejected() from None
        except stripe.PermissionError:
            raise PermissionDenied() from None
        except (stripe.StripeError, TimeoutError):
            raise ProviderUnavailable() from None
        finally:
            await http.close_async()
            http.close()

    @property
    def webhook_enabled(self) -> bool:
        return self.enabled and bool(self._config.STRIPE_WEBHOOK_SECRET)

    def verify_webhook(self, payload: bytes, signature: str) -> dict:
        try:
            return stripe.Webhook.construct_event(
                payload, signature, self._config.STRIPE_WEBHOOK_SECRET
            ).to_dict()
        except stripe.SignatureVerificationError:
            raise ValueError("Invalid webhook signature") from None

    def configuration_errors(self) -> list[str]:
        key = self._config.STRIPE_SECRET_KEY.strip()
        prefixes = ("sk_test_", "rk_test_", "sk_live_", "rk_live_")
        livemode = key.startswith(("sk_live_", "rk_live_"))
        errors = []
        if not any(key.startswith(prefix) and len(key) > len(prefix) for prefix in prefixes):
            errors.append("STRIPE_SECRET_KEY must be a Stripe secret or restricted API key.")
        for name, url in (
            ("STRIPE_SETUP_SUCCESS_URL", self._config.STRIPE_SETUP_SUCCESS_URL),
            ("STRIPE_SETUP_CANCEL_URL", self._config.STRIPE_SETUP_CANCEL_URL),
        ):
            if not self._valid_url(url, livemode):
                errors.append(
                    f"{name} must be an absolute HTTP(S) URL without credentials or a fragment; "
                    "live mode requires HTTPS."
                )
        if self._config.STRIPE_ENABLED:
            for name in ("STRIPE_CHECKOUT_SUCCESS_URL", "STRIPE_CHECKOUT_CANCEL_URL"):
                if not self._valid_url(getattr(self._config, name), livemode):
                    errors.append(f"{name} must be a valid absolute return URL.")
            if "{CHECKOUT_SESSION_ID}" not in self._config.STRIPE_CHECKOUT_SUCCESS_URL:
                errors.append("STRIPE_CHECKOUT_SUCCESS_URL must contain {CHECKOUT_SESSION_ID}.")
            for price in self.price_ids().values():
                if not price.startswith("price_"):
                    errors.append("All subscription Price IDs must be configured.")
        if "{CHECKOUT_SESSION_ID}" not in self._config.STRIPE_SETUP_SUCCESS_URL:
            errors.append("STRIPE_SETUP_SUCCESS_URL must contain {CHECKOUT_SESSION_ID}.")
        public_key = self._config.STRIPE_PUBLISHABLE_KEY.strip()
        if public_key and not public_key.startswith("pk_live_" if livemode else "pk_test_"):
            errors.append(
                "STRIPE_PUBLISHABLE_KEY must be a public key matching the secret key mode."
            )
        return errors

    @staticmethod
    def _valid_url(url: str, livemode: bool) -> bool:
        try:
            parsed = urlsplit(url)
            _ = parsed.port  # Reject malformed/out-of-range ports during configuration validation.
            return bool(
                parsed.scheme in ("http", "https")
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and not parsed.fragment
                and (not livemode or parsed.scheme == "https")
            )
        except ValueError:
            return False

    def price_ids(self) -> dict[tuple[str, str], str]:
        prices = {}
        for tier in ("plus", "pro"):
            for interval in ("monthly", "annual"):
                plan = interval if tier == "plus" else f"pro_{interval}"
                for currency in ("krw", "usd"):
                    price = getattr(
                        self._config,
                        f"STRIPE_{tier.upper()}_{interval.upper()}_{currency.upper()}_PRICE_ID",
                    ).strip()
                    if tier == "plus" and not price:
                        price = getattr(
                            self._config, f"STRIPE_{interval.upper()}_{currency.upper()}_PRICE_ID"
                        ).strip()
                    if price or tier == "plus":
                        prices[(plan, currency)] = price
        return prices

    def known_prices(self) -> dict[str, tuple[str, str]]:
        # Preserve existing subscriptions when new purchase prices change.
        legacy = {
            getattr(
                self._config, f"STRIPE_{interval.upper()}_{currency.upper()}_PRICE_ID"
            ).strip(): (
                interval,
                currency,
            )
            for interval in ("monthly", "annual")
            for currency in ("krw", "usd")
        }
        legacy.update({value: key for key, value in self.price_ids().items() if value})
        legacy.pop("", None)
        return legacy
