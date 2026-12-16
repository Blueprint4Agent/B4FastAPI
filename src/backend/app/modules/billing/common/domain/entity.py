from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Price:
    active: bool
    livemode: bool
    currency: str
    amount: int | None
    scheme: str
    interval: str | None
    interval_count: int | None
    usage: str | None


@dataclass(frozen=True, slots=True)
class CustomerIdentity:
    customer_id: str | None
    creation_key: str
    created_at: datetime
    livemode: bool
    subscription_snapshot: dict | None = None
