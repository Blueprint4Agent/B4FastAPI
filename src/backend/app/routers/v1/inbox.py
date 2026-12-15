from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.common.pagination import PageResponse
from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.inbox.get_summary import summary as summary_action
from app.usecases.inbox.list_items import list_items
from app.usecases.inbox.read_all import read_all as read_all_action
from app.usecases.inbox.read_item import read as read_action
from app.usecases.inbox.update_selected import update_selected


class InboxItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    title: str
    body: str
    action_path: str | None
    created_at: datetime
    read_at: datetime | None


class InboxSummary(BaseModel):
    unread_count: int
    latest_id: int


class InboxPage(PageResponse[InboxItem]):
    summary: InboxSummary


class InboxSelectionForm(BaseModel):
    notification_ids: list[PositiveInt] = Field(min_length=1, max_length=100)


class InboxReadAllForm(BaseModel):
    through_id: int = Field(ge=0)


router = APIRouter()


@router.get("", response_model=InboxPage, responses=error_responses(auth="user"))
@observe_service("inbox.list")
async def list_notifications(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    unread_only: bool = False,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await list_items(user.id, page, page_size, unread_only)


@router.get("/summary", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.summary")
async def summary(
    response: Response,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await summary_action(user.id)


@router.post("/read-all", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.read_all")
async def read_all(
    form: InboxReadAllForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await read_all_action(user.id, form.through_id)


@router.post(
    "/{notification_id}/read",
    response_model=InboxItem,
    responses=error_responses(read_action, auth="user"),
)
@observe_service("inbox.read")
async def read(
    notification_id: int,
    response: Response,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await read_action(user.id, notification_id)


@router.post("/read-selected", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.update_selected")
async def read_selected(
    form: InboxSelectionForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await update_selected(user.id, form.notification_ids, remove=False)


@router.delete("/selected", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.update_selected")
async def delete_selected(
    form: InboxSelectionForm,
    response: Response,
    user: UserResponse = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return await update_selected(user.id, form.notification_ids, remove=True)
