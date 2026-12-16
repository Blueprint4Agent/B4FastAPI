from urllib.parse import urlsplit

from ...domain.inputs import BillingInputs

INPUTS = BillingInputs(
    checkout=r"^cs_[A-Za-z0-9_]+$",
    method=r"^pm_[A-Za-z0-9]+$",
    invoice=r"^in_[A-Za-z0-9]+$",
    intent=r"^seti_[A-Za-z0-9]+$",
    signature_header="stripe-signature",
)


def payment_url(url: str | None) -> str | None:
    if not url:
        return None
    try:
        parsed = urlsplit(url)
        if (
            parsed.scheme == "https"
            and parsed.hostname in ("invoice.stripe.com", "pay.stripe.com")
            and not parsed.username
            and not parsed.password
            and not parsed.port
        ):
            return url
    except ValueError:
        return None
    return None


def valid_return_url(url: str, livemode: bool) -> bool:
    try:
        parsed = urlsplit(url)
        _ = parsed.port  # Reject malformed/out-of-range ports during configuration validation.
        return bool(
            parsed.scheme in ("http", "https")
            and parsed.hostname
            and not parsed.username
            and not parsed.password
            and not parsed.fragment
            and (not livemode or parsed.scheme == "https")
        )
    except ValueError:
        return False
