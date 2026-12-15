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
from app.routers.common.responses import PageResponse
from app.usecases.inquiry.change_status import change_status as change_status_action
from app.usecases.inquiry.create import create as create_action
from app.usecases.inquiry.detail import detail as detail_action
from app.usecases.inquiry.list_inquiries import (
    list_all as list_all_action,
    list_own as list_own_action,
)
from app.usecases.inquiry.reply import reply as reply_action


class InquiryStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


InquiryBodyInput = Annotated[str, Field(min_length=1, max_length=4000)]


class InquiryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request_id: UUID
    subject: str = Field(min_length=1, max_length=160)
    body: InquiryBodyInput


class InquiryReply(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request_id: UUID
    body: InquiryBodyInput


class InquiryStatusForm(BaseModel):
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


@router.get("", response_model=InquiryPage, responses=error_responses(auth="user"))
@observe_service("inquiries.list")
async def list_own(
    user: CurrentUser,
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    return await list_own_action(user.id, page, page_size, status.value if status else None)


@router.get(
    "/admin", response_model=InquiryPage, responses=error_responses(list_all_action, auth="user")
)
@observe_service("inquiries.list")
async def list_all(
    user: AdminUser,
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    return await list_all_action(page, page_size, status.value if status else None)


@router.post(
    "",
    response_model=InquiryDetail,
    responses=error_responses(create_action, auth="user", client_group="Inquiry"),
)
@observe_service("inquiries.create")
async def create(
    form: InquiryCreate,
    response: Response,
    user: CurrentUser,
):
    response.headers["Cache-Control"] = "no-store"
    return await create_action(user.id, str(form.request_id), form.subject, form.body)


@router.get(
    "/{inquiry_id}",
    response_model=InquiryDetail,
    responses=error_responses(detail_action, auth="user", client_group="Inquiry"),
)
@observe_service("inquiries.detail")
async def detail(
    inquiry_id: int,
    response: Response,
    user: CurrentUser,
):
    response.headers["Cache-Control"] = "no-store"
    return await detail_action(inquiry_id, user.id, user.role)


@router.post(
    "/{inquiry_id}/messages",
    response_model=InquiryDetail,
    responses=error_responses(reply_action, auth="user", client_group="Inquiry"),
)
@observe_service("inquiries.reply")
async def reply(
    inquiry_id: int,
    form: InquiryReply,
    response: Response,
    user: CurrentUser,
):
    response.headers["Cache-Control"] = "no-store"
    return await reply_action(inquiry_id, user.id, user.role, str(form.request_id), form.body)


@router.patch(
    "/{inquiry_id}/status",
    response_model=InquiryDetail,
    responses=error_responses(change_status_action, auth="user", client_group="Inquiry"),
)
@observe_service("inquiries.status")
async def change_status(
    inquiry_id: int,
    form: InquiryStatusForm,
    response: Response,
    user: AdminUser,
):
    response.headers["Cache-Control"] = "no-store"
    return await change_status_action(inquiry_id, form.status.value)
