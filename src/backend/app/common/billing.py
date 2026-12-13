from app.common.config.runtime import billing_config
from app.modules.billing.infrastructure.provider import StripeProvider
from app.modules.billing.interface import PaymentProvider

payments: PaymentProvider = StripeProvider(billing_config)
