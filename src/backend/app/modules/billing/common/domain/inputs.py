from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class BillingInputs:
    """Provider contract for public identifiers and signed requests."""

    webhook_max_bytes: ClassVar[int] = 262144
    checkout: str
    method: str
    invoice: str
    intent: str
    signature_header: str
