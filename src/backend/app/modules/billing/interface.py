from dataclasses import dataclass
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


class BillingModule(Protocol):
    async def authorize_deletion(self, user_id: int) -> None: ...
    def config(self) -> BillingSettings: ...
    async def plans(self) -> PlanCatalog: ...
