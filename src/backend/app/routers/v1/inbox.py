from fastapi import APIRouter, Depends, Response

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.usecases import inbox
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.inbox import (
    InboxItem,
    InboxPage,
    InboxReadAllForm,
    InboxSelectionForm,
    InboxSummary,
)

router = APIRouter(route_class=AccountRoute)


@router.get("", response_model=InboxPage)
@observe_service("inbox.list")
async def list_notifications(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    unread_only: bool = False,
    user: UserResponse = Depends(get_current_user),
) -> InboxPage:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.list_items(user.id, page, page_size, unread_only)


@router.get("/summary", response_model=InboxSummary)
@observe_service("inbox.summary")
async def summary(
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InboxSummary:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.summary(user.id)


@router.post("/read-all", response_model=InboxSummary)
@observe_service("inbox.read_all")
async def read_all(
    form: InboxReadAllForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InboxSummary:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.read_all(user.id, form.through_id)


@router.post(
    "/{notification_id}/read",
    response_model=InboxItem,
)
@errors_from(inbox.read)
@observe_service("inbox.read")
async def read(
    notification_id: int,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InboxItem:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.read(user.id, notification_id)


@router.post("/read-selected", response_model=InboxSummary)
@observe_service("inbox.update_selected")
async def read_selected(
    form: InboxSelectionForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InboxSummary:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.update_selected(user.id, form.notification_ids, remove=False)


@router.delete("/selected", response_model=InboxSummary)
@observe_service("inbox.update_selected")
async def delete_selected(
    form: InboxSelectionForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
) -> InboxSummary:
    response.headers["Cache-Control"] = "no-store"
    return await inbox.update_selected(user.id, form.notification_ids, remove=True)
