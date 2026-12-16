from dataclasses import dataclass
from datetime import UTC, datetime

from app.modules.billing.checkout.exceptions import CheckoutConflict


@dataclass(frozen=True, slots=True)
class CheckoutReservation:
    creation_key: str
    price_id: str
    expires_at: datetime

    def checked_expiry(self, price_id: str, now: datetime) -> int:
        expires_at = int(self.expires_at.replace(tzinfo=UTC).timestamp())
        if self.price_id != price_id or expires_at - int(now.timestamp()) < 31 * 60:
            raise CheckoutConflict()
        return expires_at
