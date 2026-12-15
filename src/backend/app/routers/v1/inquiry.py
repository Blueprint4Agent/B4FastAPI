from fastapi import APIRouter, Depends, Response

from app.deps import get_current_admin_user, get_current_user
from app.routers.error_contracts import AccountRoute, authenticated_group, errors_from
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.routers.observation import observe_service
from app.usecases import inquiry
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.inquiry import (
    InquiryCreate,
    InquiryDetail,
    InquiryPage,
    InquiryReply,
    InquiryStatus,
    InquiryStatusForm,
)

router = APIRouter(route_class=AccountRoute)


@router.get("", response_model=InquiryPage)
@observe_service("inquiries.list")
async def list_own(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    user: UserResponse = Depends(get_current_user),
) -> InquiryPage:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.list_own(user.id, page, page_size, status)


@router.get("/admin", response_model=InquiryPage)
@errors_from(inquiry.list_all)
@observe_service("inquiries.list")
async def list_all(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    status: InquiryStatus | None = None,
    user: UserResponse = Depends(get_current_admin_user),
) -> InquiryPage:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.list_all(page, page_size, status)


@router.post("", response_model=InquiryDetail, responses=authenticated_group("Inquiry"))
@errors_from(inquiry.create)
@observe_service("inquiries.create")
async def create(
    form: InquiryCreate,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InquiryDetail:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.create(user.id, form)


@router.get("/{inquiry_id}", response_model=InquiryDetail)
@errors_from(inquiry.detail)
@observe_service("inquiries.detail")
async def detail(
    inquiry_id: int,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InquiryDetail:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.detail(inquiry_id, user)


@router.post("/{inquiry_id}/messages", response_model=InquiryDetail)
@errors_from(inquiry.reply)
@observe_service("inquiries.reply")
async def reply(
    inquiry_id: int,
    form: InquiryReply,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InquiryDetail:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.reply(inquiry_id, user, form)


@router.patch("/{inquiry_id}/status", response_model=InquiryDetail)
@errors_from(inquiry.change_status)
@observe_service("inquiries.status")
async def change_status(
    inquiry_id: int,
    form: InquiryStatusForm,
    response: Response,
    user: UserResponse = Depends(get_current_admin_user),
) -> InquiryDetail:
    response.headers["Cache-Control"] = "no-store"
    return await inquiry.change_status(inquiry_id, form.status)
