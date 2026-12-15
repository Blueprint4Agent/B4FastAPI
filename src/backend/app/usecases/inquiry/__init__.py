from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.inquiry import (
    InquiryCreate,
    InquiryDetail,
    InquiryPage,
    InquiryReply,
    InquiryStatus,
)

from .change_status import ChangeStatus, Input as StatusInput
from .create import CreateInquiry, Input as CreateInput
from .detail import GetInquiry, Input as DetailInput
from .list_inquiries import Input as ListInput, ListInquiries
from .reply import Input as ReplyInput, ReplyToInquiry


@inject
async def list_own(
    user_id: int,
    page: int,
    page_size: int,
    status: InquiryStatus | None,
    *,
    operation: ListInquiries,
    transactions: Transactions,
) -> InquiryPage:
    result = await transactions.execute(operation, ListInput(user_id, page, page_size, status))
    return InquiryPage.model_validate(result, from_attributes=True)


@errors("INSUFFICIENT_ROLE")
@inject
async def list_all(
    page: int,
    page_size: int,
    status: InquiryStatus | None,
    *,
    operation: ListInquiries,
    transactions: Transactions,
) -> InquiryPage:
    result = await transactions.execute(operation, ListInput(None, page, page_size, status))
    return InquiryPage.model_validate(result, from_attributes=True)


@errors("INQUIRY_NOT_FOUND")
@inject
async def detail(
    inquiry_id: int,
    user: UserResponse,
    *,
    operation: GetInquiry,
    transactions: Transactions,
) -> InquiryDetail:
    result = await transactions.execute(
        operation, DetailInput(inquiry_id, user.id, user.role.value)
    )
    return InquiryDetail.model_validate(result.detail)


@errors("USER_NOT_FOUND")
@inject
async def create(
    user_id: int,
    form: InquiryCreate,
    *,
    operation: CreateInquiry,
    transactions: Transactions,
) -> InquiryDetail:
    data = CreateInput(user_id, str(form.request_id), form.subject, form.body)
    result = await transactions.execute(operation, data)
    return InquiryDetail.model_validate(result.detail)


@errors("INQUIRY_NOT_FOUND", "INQUIRY_CLOSED", "INQUIRY_THREAD_FULL")
@inject
async def reply(
    inquiry_id: int,
    user: UserResponse,
    form: InquiryReply,
    *,
    operation: ReplyToInquiry,
    transactions: Transactions,
) -> InquiryDetail:
    data = ReplyInput(inquiry_id, user.id, user.role.value, str(form.request_id), form.body)
    result = await transactions.execute(operation, data)
    return InquiryDetail.model_validate(result.detail)


@errors("INQUIRY_NOT_FOUND", "INSUFFICIENT_ROLE")
@inject
async def change_status(
    inquiry_id: int,
    status: InquiryStatus,
    *,
    operation: ChangeStatus,
    transactions: Transactions,
) -> InquiryDetail:
    result = await transactions.execute(operation, StatusInput(inquiry_id, status.value))
    return InquiryDetail.model_validate(result.detail)
