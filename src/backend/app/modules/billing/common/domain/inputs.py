from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BillingInputs:
    """Provider contract for public identifiers and signed requests."""

    checkout: str
    method: str
    invoice: str
    intent: str
    signature_header: str
