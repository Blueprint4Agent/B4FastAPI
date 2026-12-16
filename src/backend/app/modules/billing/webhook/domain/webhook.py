"""Signed events trigger refreshes. Only provider-confirmed changes trigger alerts."""

from dataclasses import dataclass

from app.modules.billing.common.domain.inputs import BillingInputs
from app.modules.billing.common.domain.records import BillingEvent, Customer, SubscriptionData
from app.modules.billing.webhook.exceptions import WebhookInvalid


@dataclass(frozen=True, slots=True)
class PlanNotice:
    subscription_id: str
    kind: str
    key: str
    price_id: str | None = None
    previous_key: str | None = None


class WebhookPolicy:
    MAX_BYTES = BillingInputs.webhook_max_bytes

    @staticmethod
    def customer(event: BillingEvent, livemode: bool) -> str | None:
        if event.livemode is not livemode:
            raise WebhookInvalid()
        return event.customer

    @staticmethod
    def notice(event: BillingEvent) -> PlanNotice | None:
        sub_id = event.subscription_id
        if sub_id is None:
            return None
        if event.kind == "ended":
            return PlanNotice(sub_id, "plan_changed", f"subscription-ended:{sub_id}")
        new_price = event.price_id
        if not new_price:
            return None
        if event.kind == "started":
            return PlanNotice(
                sub_id, "subscription_started", f"subscription-started:{sub_id}", new_price
            )
        old_price = event.previous_price_id
        if (
            event.kind != "changed"
            or event.event_id is None
            or not old_price
            or old_price == new_price
        ):
            return None
        previous_key = None
        if event.created is not None:
            previous_key = f"plan-changed:{sub_id}:{event.created}:{old_price}:{new_price}"
        return PlanNotice(
            sub_id,
            "plan_changed",
            f"plan-changed:{sub_id}:{event.event_id}",
            new_price,
            previous_key,
        )

    @staticmethod
    def confirmed_plan(
        subscription: SubscriptionData,
        customer_id: str,
        livemode: bool,
        price_id: str,
        kind: str,
        prices: dict[str, tuple[str, str]],
    ) -> str | None:
        known = prices.get(price_id)
        if (
            not known
            or subscription.customer != customer_id
            or subscription.status != "active"
            or subscription.livemode != livemode
            or subscription.price_id != price_id
            or (kind == "plan_changed" and subscription.pending_update)
        ):
            return None
        return "Pro" if known[0].startswith("pro_") else "Plus"

    @staticmethod
    def language(recipient: Customer, customer_id: str, livemode: bool) -> str:
        if recipient.id != customer_id or recipient.livemode != livemode:
            raise WebhookInvalid()
        locales = recipient.preferred_locales
        return next(
            (
                locale.split("-")[0].lower()
                for locale in locales
                if isinstance(locale, str) and locale.split("-")[0].lower() in ("ko", "en")
            ),
            "en",
        )
