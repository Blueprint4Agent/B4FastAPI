from dataclasses import dataclass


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
class HostedSetup:
    id: str
    url: str
