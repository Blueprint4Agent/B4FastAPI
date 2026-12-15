from datetime import datetime

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import PageResponse
from app.usecases.inbox.get_summary import GetSummary, Input as GetSummaryInput
from app.usecases.inbox.list_items import Input as ListItemsInput, ListItems
from app.usecases.inbox.read_all import Input as ReadAllInput, ReadAll
from app.usecases.inbox.read_item import Input as ReadItemInput, ReadItem
from app.usecases.inbox.update_selected import Input as UpdateSelectedInput, UpdateSelected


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
@inject
async def list_notifications(
    user: CurrentUser,
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    unread_only: bool = False,
    *,
    operation: ListItems,
):
    response.headers["Cache-Control"] = "no-store"
    return await operation.execute(ListItemsInput(user.id, page, page_size, unread_only))


@router.get("/summary", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.summary")
@inject
async def summary(response: Response, user: CurrentUser, *, operation: GetSummary):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(GetSummaryInput(user.id))).summary


@router.post("/read-all", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.read_all")
@inject
async def read_all(
    form: InboxReadAllForm, response: Response, user: CurrentUser, *, operation: ReadAll
):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(ReadAllInput(user.id, form.through_id))).summary


@router.post(
    "/{notification_id}/read",
    response_model=InboxItem,
    responses=error_responses(ReadItem, auth="user"),
)
@observe_service("inbox.read")
@inject
async def read(notification_id: int, response: Response, user: CurrentUser, *, operation: ReadItem):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(ReadItemInput(user.id, notification_id))).item


@router.post("/read-selected", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.update_selected")
@inject
async def read_selected(
    form: InboxSelectionForm, response: Response, user: CurrentUser, *, operation: UpdateSelected
):
    response.headers["Cache-Control"] = "no-store"
    return (
        await operation.execute(
            UpdateSelectedInput(user.id, tuple(form.notification_ids), remove=False)
        )
    ).summary


@router.delete("/selected", response_model=InboxSummary, responses=error_responses(auth="user"))
@observe_service("inbox.update_selected")
@inject
async def delete_selected(
    form: InboxSelectionForm, response: Response, user: CurrentUser, *, operation: UpdateSelected
):
    response.headers["Cache-Control"] = "no-store"
    return (
        await operation.execute(
            UpdateSelectedInput(user.id, tuple(form.notification_ids), remove=True)
        )
    ).summary
