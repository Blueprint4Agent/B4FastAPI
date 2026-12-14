from app.bindings.access import users, users_for_change
from app.bindings.inbox import inbox
from app.bindings.inquiry import inquiries
from app.common.providers.database import transactions
from app.common.usecase import errors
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


async def list_own(
    user_id: int, page: int, page_size: int, status: InquiryStatus | None
) -> InquiryPage:
    result = await transactions.execute(
        ListInquiries(inquiries, users), ListInput(user_id, page, page_size, status)
    )
    return InquiryPage.model_validate(result, from_attributes=True)


@errors("INSUFFICIENT_ROLE")
async def list_all(page: int, page_size: int, status: InquiryStatus | None) -> InquiryPage:
    result = await transactions.execute(
        ListInquiries(inquiries, users), ListInput(None, page, page_size, status)
    )
    return InquiryPage.model_validate(result, from_attributes=True)


@errors("INQUIRY_NOT_FOUND")
async def detail(inquiry_id: int, user: UserResponse) -> InquiryDetail:
    result = await transactions.execute(
        GetInquiry(inquiries, users), DetailInput(inquiry_id, user.id, user.role.value)
    )
    return InquiryDetail.model_validate(result.detail)


@errors("USER_NOT_FOUND")
async def create(user_id: int, form: InquiryCreate) -> InquiryDetail:
    data = CreateInput(user_id, str(form.request_id), form.subject, form.body)
    result = await transactions.execute(CreateInquiry(inquiries, users_for_change, inbox()), data)
    return InquiryDetail.model_validate(result.detail)


@errors("INQUIRY_NOT_FOUND", "INQUIRY_CLOSED", "INQUIRY_THREAD_FULL")
async def reply(inquiry_id: int, user: UserResponse, form: InquiryReply) -> InquiryDetail:
    data = ReplyInput(inquiry_id, user.id, user.role.value, str(form.request_id), form.body)
    result = await transactions.execute(ReplyToInquiry(inquiries, users, inbox()), data)
    return InquiryDetail.model_validate(result.detail)


@errors("INQUIRY_NOT_FOUND", "INSUFFICIENT_ROLE")
async def change_status(inquiry_id: int, status: InquiryStatus) -> InquiryDetail:
    result = await transactions.execute(
        ChangeStatus(inquiries, users, inbox()), StatusInput(inquiry_id, status.value)
    )
    return InquiryDetail.model_validate(result.detail)
