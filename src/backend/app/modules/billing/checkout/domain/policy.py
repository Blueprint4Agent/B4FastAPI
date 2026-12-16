from app.modules.billing.checkout.exceptions import BillingReviewRequired, CheckoutConflict
from app.modules.billing.common.domain.entity import PaymentRecord
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.exceptions import SessionNotFound


class CheckoutPolicy:
    @staticmethod
    def authorize_deletion(has_checkout: bool) -> None:
        if has_checkout:
            raise BillingReviewRequired()

    @staticmethod
    def check_checkout(session: PaymentRecord) -> None:
        if session.status != "open" or not session.url:
            raise CheckoutConflict()

    @staticmethod
    def checkout_paid(
        session: PaymentRecord, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        BillingPolicy.check_owner(session, customer_id, livemode)
        if session.mode != "subscription" or session.client_reference_id != str(user_id):
            raise SessionNotFound()
        subscription = session.subscription
        return bool(
            session.status == "complete"
            and session.payment_status == "paid"
            and subscription
            and not isinstance(subscription, str)
            and subscription.customer == customer_id
            and getattr(subscription, "livemode", None) == livemode
            and subscription.status == "active"
        )
