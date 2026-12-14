from ..exceptions import BillingReviewRequired, PlanUnavailable
from .entity import Price


class BillingPolicy:
    @staticmethod
    def authorize_deletion(has_checkout: bool) -> None:
        if has_checkout:
            raise BillingReviewRequired()

    @staticmethod
    def validated_amount(price: Price, plan: str, currency: str, livemode: bool) -> int:
        if (
            not price.active
            or price.livemode != livemode
            or price.currency != currency
            or price.amount is None
            or price.amount <= 0
            or price.scheme != "per_unit"
            or price.interval != ("month" if plan.endswith("monthly") else "year")
            or price.interval_count != 1
            or price.usage != "licensed"
        ):
            raise PlanUnavailable()
        return price.amount
