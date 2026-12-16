from dataclasses import dataclass
from typing import Protocol

from app.modules.billing.common.interface import BillingSettings, PlanPrice


@dataclass(frozen=True, slots=True)
class PlanCatalog:
    enabled: bool
    livemode: bool
    prices: tuple[PlanPrice, ...]


class BillingCatalogModule(Protocol):
    def config(self) -> BillingSettings: ...
    async def initialize(self) -> bool: ...
    async def check_connection(self) -> None: ...
    async def plans(self) -> PlanCatalog: ...
