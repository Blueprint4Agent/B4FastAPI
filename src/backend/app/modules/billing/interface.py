from dataclasses import dataclass, field
from typing import Protocol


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
    address_fields: dict[str, str] = field(default_factory=dict)
    default_payment_method: str | None = None


@dataclass(frozen=True, slots=True)
class CardSetup:
    id: str
    client_secret: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class CardStatus:
    registered: bool


class BillingModule(Protocol):
    async def authorize_deletion(self, user_id: int) -> None: ...
    def config(self) -> BillingSettings: ...
    async def plans(self) -> PlanCatalog: ...

    async def create_setup(self, user_id: int, request_id: str) -> HostedSetup: ...
    async def setup_status(self, user_id: int, session_id: str) -> HostedStatus: ...
    async def list_payment_methods(
        self, user_id: int, method_type: str, limit: int, starting_after: str | None
    ) -> MethodPage: ...
    async def profile(self, user_id: int) -> Profile: ...
    async def update_profile(
        self, user_id: int, request_id: str, email: str, name: str, address: dict[str, str]
    ) -> Profile: ...
    async def manage_method(
        self, user_id: int, method_id: str, request_id: str, action: str
    ) -> Profile: ...
    async def create_card_setup(self, user_id: int, request_id: str) -> CardSetup: ...
    async def card_setup_status(self, user_id: int, intent_id: str) -> CardStatus: ...
