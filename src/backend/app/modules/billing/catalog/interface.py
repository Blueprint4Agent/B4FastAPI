from dataclasses import dataclass
from typing import Protocol

from app.modules.billing.common.interface import PlanPrice


@dataclass(frozen=True, slots=True)
class PlanCatalog:
    enabled: bool
    livemode: bool
    prices: tuple[PlanPrice, ...]


class BillingCatalogModule(Protocol):
    async def plans(self) -> PlanCatalog: ...
