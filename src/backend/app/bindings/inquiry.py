from app.common.providers.database import transactions
from app.modules.inquiry.infrastructure.repository import SqlInquiryRepository
from app.modules.inquiry.module import InquiryModuleImpl

inquiries = InquiryModuleImpl(SqlInquiryRepository(transactions.current_session))
