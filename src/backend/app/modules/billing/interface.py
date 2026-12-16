from collections.abc import AsyncIterable
from dataclasses import dataclass, field
from typing import Protocol, TypedDict

from app.common.domain.email import Email


class AddressFields(TypedDict, total=False):
    country: str
    city: str
    state: str
    line1: str
    line2: str
    postal_code: str


@dataclass(frozen=True, slots=True)
class BillingSettings:
    enabled: bool
    livemode: bool
    publishable_key: str | None


@dataclass(frozen=True, slots=True)
class PlanPrice:
    plan: str
    currency: str
    amount: int


@dataclass(frozen=True, slots=True)
class PlanCatalog:
    enabled: bool
    livemode: bool
    prices: tuple[PlanPrice, ...]


@dataclass(frozen=True, slots=True)
class HostedSetup:
    id: str
    url: str


@dataclass(frozen=True, slots=True)
class HostedStatus:
    id: str
    status: str
    registered: bool


@dataclass(frozen=True, slots=True)
class MethodSummary:
    id: str
    type: str
    brand: str | None
    last4: str | None
    exp_month: int | None
    exp_year: int | None


@dataclass(frozen=True, slots=True)
class MethodPage:
    items: tuple[MethodSummary, ...]
    has_more: bool
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True)
class Profile:
    portal_enabled: bool
    email: str | None = None
    name: str | None = None
    address: tuple[str, ...] = ()
    address_fields: AddressFields = field(default_factory=AddressFields)
    default_payment_method: str | None = None


@dataclass(frozen=True, slots=True)
class CardSetup:
    id: str
    client_secret: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class CardStatus:
    registered: bool


@dataclass(frozen=True, slots=True)
class SubscriptionInfo:
    plan: str
    status: str
    currency: str | None = None
    current_period_end: int | None = None
    cancel_at_period_end: bool = False
    has_subscription: bool = False
    can_manage: bool = False
    payment_required: bool = False
    payment_url: str | None = None
    change_version: str | None = None
    pending_plan: str | None = None
    pending_effective_at: int | None = None


@dataclass(frozen=True, slots=True)
class CheckoutStatus:
    id: str
    status: str
    paid: bool


@dataclass(frozen=True, slots=True)
class InvoiceSummary:
    id: str
    number: str | None
    created: int
    status: str
    amount: int
    currency: str
    url: str | None


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    description: str
    amount: int
    quantity: int | None


@dataclass(frozen=True, slots=True)
class InvoiceDetail(InvoiceSummary):
    subtotal: int
    total: int
    amount_paid: int
    amount_due: int
    pdf_url: str | None
    lines: tuple[InvoiceLine, ...]
    lines_has_more: bool


@dataclass(frozen=True, slots=True)
class InvoicePage:
    items: tuple[InvoiceSummary, ...]
    has_more: bool
    next_cursor: str | None = None


@dataclass(frozen=True, slots=True)
class WebhookNotice:
    subscription_id: str
    kind: str
    key: str
    price_id: str | None
    previous_key: str | None

    @property
    def title(self) -> str:
        return "Subscription started" if self.kind == "subscription_started" else "Plan changed"


@dataclass(frozen=True, slots=True)
class WebhookEvent:
    user_id: int
    customer_id: str
    notice: WebhookNotice | None


class BillingCatalogModule(Protocol):
    def config(self) -> BillingSettings: ...
    async def initialize(self) -> bool: ...
    async def check_connection(self) -> None: ...
    async def plans(self) -> PlanCatalog: ...


class BillingAccountModule(Protocol):
    async def authorize_deletion(self, user_id: int) -> None: ...
    async def create_setup(self, user_id: int, request_id: str) -> HostedSetup: ...
    async def setup_status(self, user_id: int, session_id: str) -> HostedStatus: ...
    async def list_payment_methods(
        self, user_id: int, method_type: str, limit: int, starting_after: str | None
    ) -> MethodPage: ...
    async def profile(self, user_id: int) -> Profile: ...
    async def update_profile(
        self, user_id: int, request_id: str, email: Email, name: str, address: AddressFields
    ) -> Profile: ...
    async def manage_method(
        self, user_id: int, method_id: str, request_id: str, action: str
    ) -> Profile: ...
    async def create_card_setup(self, user_id: int, request_id: str) -> CardSetup: ...
    async def card_setup_status(self, user_id: int, intent_id: str) -> CardStatus: ...


class BillingSubscriptionModule(Protocol):
    async def subscription(self, user_id: int) -> SubscriptionInfo: ...
    async def reconciliation_user_ids(self) -> list[int]: ...
    async def try_sync_subscription(self, user_id: int) -> bool: ...
    async def sync_subscription(self, user_id: int) -> SubscriptionInfo: ...
    async def change_subscription(
        self, user_id: int, plan: str, expected_version: str, request_id: str
    ) -> SubscriptionInfo: ...


class BillingCheckoutModule(Protocol):
    async def create_checkout(self, user_id: int, plan: str, currency: str) -> HostedSetup: ...
    async def checkout_status(self, user_id: int, session_id: str) -> CheckoutStatus: ...


class BillingInvoiceModule(Protocol):
    async def list_invoices(
        self, user_id: int, limit: int, starting_after: str | None
    ) -> InvoicePage: ...
    async def invoice_detail(self, user_id: int, invoice_id: str) -> InvoiceDetail: ...


class BillingPortalModule(Protocol):
    async def create_portal_session(
        self, user_id: int, request_id: str, flow: str
    ) -> HostedSetup: ...


class BillingWebhookModule(Protocol):
    async def verify_webhook(
        self, chunks: AsyncIterable[bytes], signature: str
    ) -> WebhookEvent | None: ...
    async def refresh_from_webhook(self, event: WebhookEvent) -> str | None: ...
    async def notification_language(self, customer_id: str) -> str: ...
