from app.modules.billing.checkout.exceptions import BillingReviewRequired, CheckoutConflict
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.domain.records import HostedSession
from app.modules.billing.common.exceptions import SessionNotFound


class CheckoutPolicy:
    @staticmethod
    def authorize_deletion(has_checkout: bool) -> None:
        if has_checkout:
            raise BillingReviewRequired()

    @staticmethod
    def check_checkout(session: HostedSession) -> None:
        if session.status != "open" or not session.url:
            raise CheckoutConflict()

    @staticmethod
    def checkout_paid(
        session: HostedSession, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        BillingPolicy.check_owner(session, customer_id, livemode)
        if session.mode != "subscription" or session.reference != str(user_id):
            raise SessionNotFound()
        return bool(
            session.status == "complete"
            and session.paid
            and session.linked_customer == customer_id
            and session.linked_live is livemode
            and session.linked_status == "active"
        )
