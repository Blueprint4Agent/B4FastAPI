from app.common.config.runtime import billing_config
from app.common.database import transactions
from app.modules.billing.infrastructure.provider import StripeProvider
from app.modules.billing.infrastructure.repository import SqlBillingRepository
from app.modules.billing.interface import PaymentProvider
from app.modules.billing.module import BillingModuleImpl

payments: PaymentProvider = StripeProvider(billing_config)


billing = BillingModuleImpl(SqlBillingRepository(transactions.current_session))
