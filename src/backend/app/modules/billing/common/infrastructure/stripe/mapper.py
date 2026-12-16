import json
from collections.abc import Callable
from typing import TypeVar

import stripe

from ...domain import records
from ...exceptions import ProviderUnavailable
from .validator import payment_url

T = TypeVar("T")


def _data(value) -> dict:
    if isinstance(value, stripe.StripeObject):
        return value.to_dict()
    return value if isinstance(value, dict) else {}


def _id(value) -> str | None:
    return value if isinstance(value, str) else _data(value).get("id")


def page(value, convert: Callable[[dict], T]) -> records.Page[T]:
    raw = _data(value)
    return records.Page(tuple(convert(row) for row in raw["data"]), raw["has_more"])


def portal(value) -> records.Portal:
    raw = _data(value)
    features = raw["features"]
    return records.Portal(
        raw["id"],
        raw["active"],
        raw["livemode"],
        cancellation=features["subscription_cancel"]["enabled"],
        plan_changes=features["subscription_update"]["enabled"],
        profile=features["customer_update"]["enabled"],
        methods=features["payment_method_update"]["enabled"],
        invoices=features["invoice_history"]["enabled"],
        editable=frozenset(features["customer_update"]["allowed_updates"]),
    )


def customer(value) -> records.Customer:
    raw = _data(value)
    return records.Customer(
        raw["id"],
        raw.get("livemode"),
        bool(raw.get("deleted")),
        raw.get("email"),
        raw.get("name"),
        _data(raw.get("address")),
        _id(_data(raw.get("invoice_settings")).get("default_payment_method")),
        tuple(raw.get("preferred_locales") or ()),
    )


def method(value) -> records.Method:
    raw = _data(value)
    card = _data(raw.get("card")) if raw.get("type") == "card" else {}
    return records.Method(
        raw["id"],
        raw.get("customer"),
        raw.get("livemode"),
        raw.get("type"),
        card.get("brand"),
        card.get("last4"),
        card.get("exp_month"),
        card.get("exp_year"),
    )


def intent(value) -> records.Intent:
    raw = _data(value)
    return records.Intent(
        raw["id"],
        raw.get("customer"),
        raw.get("livemode"),
        raw.get("status"),
        bool(raw.get("payment_method")),
        raw.get("client_secret"),
    )


def hosted(value) -> records.HostedSession:
    raw = _data(value)
    linked = _data(raw.get("setup_intent" if raw.get("mode") == "setup" else "subscription"))
    return records.HostedSession(
        id=raw["id"],
        url=raw.get("url"),
        status=raw.get("status"),
        customer=raw.get("customer"),
        livemode=raw.get("livemode"),
        reference=raw.get("client_reference_id"),
        mode=raw.get("mode"),
        paid=raw.get("payment_status") == "paid",
        linked_customer=linked.get("customer"),
        linked_live=linked.get("livemode"),
        linked_status=linked.get("status"),
        registered=bool(linked.get("payment_method")),
    )


def payment_link(value) -> records.PaymentLink:
    raw = _data(value)
    return records.PaymentLink(
        raw.get("customer"), raw.get("livemode"), payment_url(raw.get("hosted_invoice_url"))
    )


def invoice(value) -> records.Invoice:
    raw = _data(value)
    if not {"id", "created", "currency", "amount_paid", "amount_due"}.issubset(raw):
        raise ProviderUnavailable()
    lines = _data(raw.get("lines"))
    return records.Invoice(
        id=raw["id"],
        customer=raw.get("customer"),
        livemode=raw.get("livemode"),
        number=raw.get("number"),
        created=raw["created"],
        status=raw.get("status"),
        currency=raw["currency"],
        subtotal=raw.get("subtotal"),
        total=raw.get("total"),
        amount_paid=raw["amount_paid"],
        amount_due=raw["amount_due"],
        url=payment_url(raw.get("hosted_invoice_url")),
        pdf_url=raw.get("invoice_pdf"),
        lines=tuple(
            records.InvoiceLine(line.get("description"), line["amount"], line.get("quantity"))
            for line in lines.get("data", [])
        ),
        lines_has_more=lines.get("has_more", False),
    )


def _single(items) -> dict:
    return _data(items[0]) if isinstance(items, list) and len(items) == 1 else {}


def schedule(value) -> records.Schedule:
    raw = _data(value)
    metadata = _data(raw.get("metadata"))
    phases = []
    for phase in raw.get("phases", []):
        item = _single(phase.get("items"))
        phases.append(
            records.Phase(
                phase["start_date"],
                _id(item.get("price")),
                item.get("quantity", 1),
                json.dumps(phase, sort_keys=True),
            )
        )
    return records.Schedule(
        raw["id"],
        raw.get("customer"),
        tuple(phases),
        _data(raw.get("current_phase")).get("start_date"),
        managed=metadata.get("b4a_managed") == "period_end_v1",
        annotated=bool(metadata),
    )


def subscription(value) -> records.SubscriptionData:
    raw = _data(value)
    item = _single(_data(raw.get("items")).get("data"))
    if not raw.get("id") or not raw.get("status"):
        raise ProviderUnavailable()
    pending = raw.get("pending_update")
    return records.SubscriptionData(
        id=raw["id"],
        customer=raw.get("customer"),
        livemode=raw.get("livemode"),
        status=raw.get("status"),
        currency=raw.get("currency"),
        cancel_at_period_end=raw.get("cancel_at_period_end", False),
        schedule=_id(raw.get("schedule")),
        item_id=item.get("id"),
        price_id=_id(item.get("price")),
        quantity=item.get("quantity", 1),
        period_end=item.get("current_period_end"),
        pending_update=bool(pending),
        pending_expires_at=_data(pending).get("expires_at"),
        latest_invoice=_id(raw.get("latest_invoice")),
        default_method=_id(raw.get("default_payment_method")),
        automatic=raw.get("collection_method", "charge_automatically") == "charge_automatically",
        has_adjustments=any(
            raw.get(k)
            for k in (
                "discounts",
                "default_tax_rates",
                "trial_end",
                "pause_collection",
                "transfer_data",
            )
        )
        or bool(item.get("discounts") or item.get("tax_rates")),
    )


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


def _subscription_price_id(obj: dict) -> str:
    items = _data(obj.get("items")).get("data", [])
    if not isinstance(items, list) or len(items) != 1:
        return ""
    return _data(_data(items[0]).get("price")).get("id", "")


def _invoice_price(obj: dict) -> str:
    lines = _data(obj.get("lines"))
    items = lines.get("data", [])
    if lines.get("has_more") or not isinstance(items, list) or len(items) != 1:
        return ""
    line = _data(items[0])
    return _data(line.get("price")).get("id", "") or _data(
        _data(line.get("pricing")).get("price_details")
    ).get("price", "")


def event(raw: dict) -> records.BillingEvent:
    name = raw.get("type")
    data = _data(raw.get("data"))
    obj = _data(data.get("object"))
    customer_id = obj.get("customer") if isinstance(name, str) and name in SYNC_EVENTS else None
    sub_id = obj.get("id")
    kind = "sync"
    price = previous = None
    if (
        name == "invoice.paid"
        and obj.get("billing_reason") == "subscription_create"
        and obj.get("status") == "paid"
    ):
        kind = "started"
        sub_id = obj.get("subscription") or _data(
            _data(obj.get("parent")).get("subscription_details")
        ).get("subscription")
        price = _invoice_price(obj)
    elif (
        name == "customer.subscription.deleted"
        and obj.get("status") == "canceled"
        and _data(obj.get("cancellation_details")).get("reason") == "cancellation_requested"
    ):
        kind = "ended"
    elif (
        name == "customer.subscription.updated"
        and obj.get("status") == "active"
        and not obj.get("pending_update")
    ):
        kind = "changed"
        price = _subscription_price_id(obj)
        previous = _subscription_price_id(_data(data.get("previous_attributes")))
    return records.BillingEvent(
        raw.get("livemode"),
        customer_id if isinstance(customer_id, str) else None,
        kind,
        sub_id if isinstance(sub_id, str) else None,
        price if isinstance(price, str) else None,
        previous if isinstance(previous, str) else None,
        raw.get("id") if isinstance(raw.get("id"), str) else None,
        raw.get("created") if isinstance(raw.get("created"), int) else None,
    )
