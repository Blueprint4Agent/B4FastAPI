from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field

from app.http.dependencies.authentication import AdminUser, CurrentUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import PageResponse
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


class InquiryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject: str
    status: InquiryStatus
    created_at: datetime
    updated_at: datetime
    requester_name: str
    requester_email: str


class InquiryMessageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    author_role: str
    body: str
    created_at: datetime


class InquiryDetail(InquiryItem):
    messages: list[InquiryMessageItem]


class InquiryPage(PageResponse[InquiryItem]):
    pass


router = APIRouter()


@router.get("", response_model=InquiryPage)
@observe_service("inquiries.list")
@inject
async def list_own(
    user: CurrentUser,
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    *,
    operation: ListInquiries,
):
    response.headers["Cache-Control"] = "no-store"
    return await operation.execute(
        ListInquiriesInput(user.id, page, page_size, status.value if status else None)
    )


@router.get(
    "/admin",
    response_model=InquiryPage,
)
@observe_service("inquiries.list")
@inject
async def list_all(
    user: AdminUser,
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    *,
    operation: ListInquiries,
):
    response.headers["Cache-Control"] = "no-store"
    return await operation.execute(
        ListInquiriesInput(None, page, page_size, status.value if status else None)
    )


@router.post(
    "",
    response_model=InquiryDetail,
    responses=error_responses(client_group="Inquiry"),
)
@observe_service("inquiries.create")
@inject
async def create(
    form: InquiryCreate, response: Response, user: CurrentUser, *, operation: CreateInquiry
):
    response.headers["Cache-Control"] = "no-store"
    return (
        await operation.execute(
            CreateInquiryInput(user.id, str(form.request_id), form.subject, form.body)
        )
    ).detail


@router.get(
    "/{inquiry_id}",
    response_model=InquiryDetail,
    responses=error_responses("INQUIRY_NOT_FOUND", client_group="Inquiry"),
)
@observe_service("inquiries.detail")
@inject
async def detail(inquiry_id: int, response: Response, user: CurrentUser, *, operation: GetInquiry):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(GetInquiryInput(inquiry_id, user.id, user.role))).detail


@router.post(
    "/{inquiry_id}/messages",
    response_model=InquiryDetail,
    responses=error_responses(
        "INQUIRY_NOT_FOUND",
        "INQUIRY_CLOSED",
        "INQUIRY_THREAD_FULL",
        client_group="Inquiry",
    ),
)
@observe_service("inquiries.reply")
@inject
async def reply(
    inquiry_id: int,
    form: InquiryReply,
    response: Response,
    user: CurrentUser,
    *,
    operation: ReplyToInquiry,
):
    response.headers["Cache-Control"] = "no-store"
    return (
        await operation.execute(
            ReplyToInquiryInput(inquiry_id, user.id, user.role, str(form.request_id), form.body)
        )
    ).detail


@router.patch(
    "/{inquiry_id}/status",
    response_model=InquiryDetail,
    responses=error_responses("INQUIRY_NOT_FOUND", client_group="Inquiry"),
)
@observe_service("inquiries.status")
@inject
async def change_status(
    inquiry_id: int,
    form: InquiryStatusForm,
    response: Response,
    user: AdminUser,
    *,
    operation: ChangeStatus,
):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(ChangeStatusInput(inquiry_id, form.status.value))).detail
