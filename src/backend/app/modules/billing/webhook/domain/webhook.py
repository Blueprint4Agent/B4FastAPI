"""Signed events trigger refreshes. Only provider-confirmed changes trigger alerts."""

from dataclasses import dataclass

from app.modules.billing.webhook.exceptions import WebhookInvalid

SYNC_EVENTS = {
    "customer.subscription.created",
    "customer.subscription.updated",
    "customer.subscription.deleted",
    "customer.subscription.paused",
    "customer.subscription.resumed",
    "invoice.paid",
    "invoice.payment_failed",
    "invoice.payment_action_required",
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
    "checkout.session.async_payment_failed",
    "subscription_schedule.updated",
    "subscription_schedule.released",
    "subscription_schedule.canceled",
    "subscription_schedule.completed",
    "subscription_schedule.aborted",
}


def _mapping(value) -> dict:
    return value if isinstance(value, dict) else {}


def subscription_price_id(obj: dict) -> str:
    items = _mapping(obj.get("items")).get("data", [])
    if not isinstance(items, list) or len(items) != 1:
        return ""
    return _mapping(_mapping(items[0]).get("price")).get("id", "")


def _invoice_price(obj: dict) -> str:
    lines = _mapping(obj.get("lines"))
    items = lines.get("data", [])
    if lines.get("has_more") or not isinstance(items, list) or len(items) != 1:
        return ""
    line = _mapping(items[0])
    return _mapping(line.get("price")).get("id", "") or _mapping(
        _mapping(line.get("pricing")).get("price_details")
    ).get("price", "")


@dataclass(frozen=True, slots=True)
class PlanNotice:
    subscription_id: str
    kind: str
    key: str
    price_id: str | None = None
    previous_key: str | None = None


class WebhookPolicy:
    MAX_BYTES = 262144

    @staticmethod
    def customer(event: dict, livemode: bool) -> str | None:
        if event.get("livemode") is not livemode:
            raise WebhookInvalid()
        kind = event.get("type")
        if not isinstance(kind, str) or kind not in SYNC_EVENTS:
            return None
        customer = _mapping(_mapping(event.get("data")).get("object")).get("customer")
        return customer if isinstance(customer, str) else None

    @staticmethod
    def notice(event: dict) -> PlanNotice | None:
        data = _mapping(event.get("data"))
        obj = _mapping(data.get("object"))
        sub_id = obj.get("id")
        if event["type"] == "invoice.paid":
            if obj.get("billing_reason") != "subscription_create" or obj.get("status") != "paid":
                return None
            sub_id = obj.get("subscription") or _mapping(
                _mapping(obj.get("parent")).get("subscription_details")
            ).get("subscription")
            price = _invoice_price(obj)
            if isinstance(sub_id, str) and isinstance(price, str) and price:
                return PlanNotice(
                    sub_id, "subscription_started", f"subscription-started:{sub_id}", price
                )
        if not isinstance(sub_id, str):
            return None
        if event["type"] == "customer.subscription.deleted":
            reason = _mapping(obj.get("cancellation_details")).get("reason")
            if obj.get("status") == "canceled" and reason == "cancellation_requested":
                return PlanNotice(sub_id, "plan_changed", f"subscription-ended:{sub_id}")
        if event["type"] != "customer.subscription.updated" or not isinstance(event.get("id"), str):
            return None
        old_price = subscription_price_id(_mapping(data.get("previous_attributes")))
        new_price = subscription_price_id(obj)
        if (
            not isinstance(old_price, str)
            or not isinstance(new_price, str)
            or not old_price
            or not new_price
            or old_price == new_price
            or obj.get("status") != "active"
            or obj.get("pending_update")
        ):
            return None
        previous_key = None
        if isinstance(event.get("created"), int):
            previous_key = f"plan-changed:{sub_id}:{event['created']}:{old_price}:{new_price}"
        return PlanNotice(
            sub_id, "plan_changed", f"plan-changed:{sub_id}:{event['id']}", new_price, previous_key
        )

    @staticmethod
    def confirmed_plan(
        subscription: dict,
        customer_id: str,
        livemode: bool,
        price_id: str,
        kind: str,
        prices: dict[str, tuple[str, str]],
    ) -> str | None:
        known = prices.get(price_id)
        if (
            not known
            or subscription.get("customer") != customer_id
            or subscription.get("status") != "active"
            or subscription.get("livemode") != livemode
            or subscription_price_id(subscription) != price_id
            or (kind == "plan_changed" and subscription.get("pending_update"))
        ):
            return None
        return "Pro" if known[0].startswith("pro_") else "Plus"

    @staticmethod
    def language(recipient, customer_id: str, livemode: bool) -> str:
        if recipient.id != customer_id or recipient.livemode != livemode:
            raise WebhookInvalid()
        locales = getattr(recipient, "preferred_locales", []) or []
        return next(
            (
                locale.split("-")[0].lower()
                for locale in locales
                if isinstance(locale, str) and locale.split("-")[0].lower() in ("ko", "en")
            ),
            "en",
        )
