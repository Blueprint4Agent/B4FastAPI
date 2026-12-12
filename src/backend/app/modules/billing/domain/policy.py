from ..exceptions import BillingReviewRequired


class BillingPolicy:
    @staticmethod
    def authorize_deletion(has_checkout: bool) -> None:
        if has_checkout:
            raise BillingReviewRequired()
