from typing import Protocol

from app.modules.billing.checkout.domain.entity import CheckoutReservation


class CheckoutRepository(Protocol):
    async def has_checkout(self, user_id: int) -> bool: ...

    async def reserve_checkout(
        self, user_id: int, livemode: bool, price_id: str
    ) -> CheckoutReservation: ...
