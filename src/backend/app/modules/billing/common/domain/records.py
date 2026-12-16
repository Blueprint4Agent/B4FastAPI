"""Detached results of payment operations. No SDK objects or response dictionaries."""

from dataclasses import dataclass, field
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    data: tuple[T, ...]
    has_more: bool


@dataclass(frozen=True, slots=True)
class Portal:
    id: str
    active: bool
    livemode: bool
    cancellation: bool
    plan_changes: bool
    profile: bool
    methods: bool
    invoices: bool
    editable: frozenset[str]


@dataclass(frozen=True, slots=True)
class Customer:
    id: str
    livemode: bool | None
    deleted: bool
    email: str | None
    name: str | None
    address: dict[str, str]
    default_method: str | None
    preferred_locales: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Method:
    id: str
    customer: str | None
    livemode: bool | None
    type: str
    brand: str | None
    last4: str | None
    exp_month: int | None
    exp_year: int | None


@dataclass(frozen=True, slots=True)
class Intent:
    id: str
    customer: str | None
    livemode: bool | None
    status: str | None
    registered: bool
    client_secret: str | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class HostedSession:
    id: str
    url: str | None
    status: str | None
    customer: str | None
    livemode: bool | None
    reference: str | None
    mode: str | None
    paid: bool
    linked_customer: str | None
    linked_live: bool | None
    linked_status: str | None
    registered: bool


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    description: str | None
    amount: int
    quantity: int | None


@dataclass(frozen=True, slots=True)
class PaymentLink:
    customer: str | None
    livemode: bool | None
    url: str | None


@dataclass(frozen=True, slots=True)
class Invoice:
    id: str
    customer: str | None
    livemode: bool | None
    number: str | None
    created: int
    status: str | None
    currency: str
    subtotal: int | None
    total: int | None
    amount_paid: int
    amount_due: int
    url: str | None
    pdf_url: str | None
    lines: tuple[InvoiceLine, ...]
    lines_has_more: bool


@dataclass(frozen=True, slots=True)
class Phase:
    start_date: int
    price_id: str | None
    quantity: int | None
    revision: str


@dataclass(frozen=True, slots=True)
class Schedule:
    id: str
    customer: str | None
    phases: tuple[Phase, ...] = ()
    start: int | None = None
    managed: bool = False
    annotated: bool = False


@dataclass(frozen=True, slots=True)
class SubscriptionData:
    id: str
    customer: str | None = None
    livemode: bool | None = None
    status: str | None = None
    currency: str | None = None
    cancel_at_period_end: bool = False
    schedule: str | None = None
    item_id: str | None = None
    price_id: str | None = None
    quantity: int | None = None
    period_end: int | None = None
    pending_update: bool = False
    pending_expires_at: int | None = None
    latest_invoice: str | None = None
    default_method: str | None = None
    automatic: bool = False
    has_adjustments: bool = False


@dataclass(frozen=True, slots=True)
class BillingEvent:
    livemode: bool | None
    customer: str | None
    kind: str
    subscription_id: str | None
    price_id: str | None
    previous_price_id: str | None
    event_id: str | None
    created: int | None
