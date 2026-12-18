from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import ConfigDict, Field

from app.http.dependencies.authentication import AdminUser, CurrentUser
from app.http.dependencies.cache import no_store
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import PageResponse, ResponseModel
from app.usecases.inquiry.change_status import ChangeStatus, Input as ChangeStatusInput
from app.usecases.inquiry.create import CreateInquiry, Input as CreateInquiryInput
from app.usecases.inquiry.detail import GetInquiry, Input as GetInquiryInput
from app.usecases.inquiry.list_inquiries import Input as ListInquiriesInput, ListInquiries
from app.usecases.inquiry.reply import Input as ReplyToInquiryInput, ReplyToInquiry


class InquiryStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


InquiryBodyInput = Annotated[str, Field(min_length=1, max_length=4000)]


class InquiryCreate(RequestModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request_id: UUID
    subject: str = Field(min_length=1, max_length=160)
    body: InquiryBodyInput


class InquiryReply(RequestModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request_id: UUID
    body: InquiryBodyInput


class InquiryStatusForm(RequestModel):
    status: InquiryStatus


class InquiryItem(ResponseModel):
    id: int
    subject: str
    status: InquiryStatus
    created_at: datetime
    updated_at: datetime
    requester_name: str
    requester_email: str


class InquiryMessageItem(ResponseModel):
    id: int
    author_role: str
    body: str
    created_at: datetime


class InquiryDetail(InquiryItem):
    messages: list[InquiryMessageItem]


class InquiryPage(PageResponse[InquiryItem]):
    pass


router = APIRouter(dependencies=[Depends(no_store)])


@router.get("", response_model=InquiryPage)
@inject
async def list_own(
    user: CurrentUser,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    *,
    operation: ListInquiries,
) -> InquiryPage:
    output = await operation.execute(
        ListInquiriesInput(user.id, page, page_size, status.value if status else None)
    )
    return InquiryPage.model_validate(output)


@router.get(
    "/admin",
    response_model=InquiryPage,
)
@inject
async def list_all(
    user: AdminUser,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    *,
    operation: ListInquiries,
) -> InquiryPage:
    output = await operation.execute(
        ListInquiriesInput(None, page, page_size, status.value if status else None)
    )
    return InquiryPage.model_validate(output)


@router.post(
    "",
    response_model=InquiryDetail,
)
@inject
async def create(
    form: InquiryCreate, user: CurrentUser, *, operation: CreateInquiry
) -> InquiryDetail:
    output = await operation.execute(
        CreateInquiryInput(user.id, str(form.request_id), form.subject, form.body)
    )
    return InquiryDetail.model_validate(output.detail)


@router.get(
    "/{inquiry_id}",
    response_model=InquiryDetail,
    responses=error_responses("INQUIRY_NOT_FOUND"),
)
@inject
async def detail(inquiry_id: int, user: CurrentUser, *, operation: GetInquiry) -> InquiryDetail:
    output = await operation.execute(GetInquiryInput(inquiry_id, user.id, user.role))
    return InquiryDetail.model_validate(output.detail)


@router.post(
    "/{inquiry_id}/messages",
    response_model=InquiryDetail,
    responses=error_responses(
        "INQUIRY_NOT_FOUND",
        "INQUIRY_CLOSED",
        "INQUIRY_THREAD_FULL",
    ),
)
@inject
async def reply(
    inquiry_id: int,
    form: InquiryReply,
    user: CurrentUser,
    *,
    operation: ReplyToInquiry,
) -> InquiryDetail:
    output = await operation.execute(
        ReplyToInquiryInput(inquiry_id, user.id, user.role, str(form.request_id), form.body)
    )
    return InquiryDetail.model_validate(output.detail)


@router.patch(
    "/{inquiry_id}/status",
    response_model=InquiryDetail,
    responses=error_responses("INQUIRY_NOT_FOUND"),
)
@inject
async def change_status(
    inquiry_id: int,
    form: InquiryStatusForm,
    user: AdminUser,
    *,
    operation: ChangeStatus,
) -> InquiryDetail:
    output = await operation.execute(ChangeStatusInput(inquiry_id, form.status.value))
    return InquiryDetail.model_validate(output.detail)
