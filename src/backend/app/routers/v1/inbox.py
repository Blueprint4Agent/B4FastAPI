from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import Field, PositiveInt

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import PageResponse, ResponseModel
from app.usecases.inbox.get_summary import GetSummary, Input as GetSummaryInput
from app.usecases.inbox.list_items import Input as ListItemsInput, ListItems
from app.usecases.inbox.read_all import Input as ReadAllInput, ReadAll
from app.usecases.inbox.read_item import Input as ReadItemInput, ReadItem
from app.usecases.inbox.update_selected import Input as UpdateSelectedInput, UpdateSelected


class InboxItem(ResponseModel):
    id: int
    kind: str
    title: str
    body: str
    action_path: str | None
    created_at: datetime
    read_at: datetime | None


class InboxSummary(ResponseModel):
    unread_count: int
    latest_id: int


class InboxPage(PageResponse[InboxItem]):
    summary: InboxSummary


class InboxSelectionForm(RequestModel):
    notification_ids: list[PositiveInt] = Field(min_length=1, max_length=100)


class InboxReadAllForm(RequestModel):
    through_id: int = Field(ge=0)


router = APIRouter(dependencies=[Depends(no_store)])


@router.get("", response_model=InboxPage)
@inject
async def list_notifications(
    user: CurrentUser,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    unread_only: bool = False,
    *,
    operation: ListItems,
) -> InboxPage:
    output = await operation.execute(ListItemsInput(user.id, page, page_size, unread_only))
    return InboxPage.model_validate(output)


@router.get("/summary", response_model=InboxSummary)
@inject
async def summary(user: CurrentUser, *, operation: GetSummary) -> InboxSummary:
    output = await operation.execute(GetSummaryInput(user.id))
    return InboxSummary.model_validate(output.summary)


@router.post("/read-all", response_model=InboxSummary)
@inject
async def read_all(
    form: InboxReadAllForm, user: CurrentUser, *, operation: ReadAll
) -> InboxSummary:
    output = await operation.execute(ReadAllInput(user.id, form.through_id))
    return InboxSummary.model_validate(output.summary)


@router.post(
    "/{notification_id}/read",
    response_model=InboxItem,
    responses=error_responses("INBOX_NOT_FOUND"),
)
@inject
async def read(notification_id: int, user: CurrentUser, *, operation: ReadItem) -> InboxItem:
    output = await operation.execute(ReadItemInput(user.id, notification_id))
    return InboxItem.model_validate(output.item)


@router.post("/read-selected", response_model=InboxSummary)
@inject
async def read_selected(
    form: InboxSelectionForm, user: CurrentUser, *, operation: UpdateSelected
) -> InboxSummary:
    output = await operation.execute(
        UpdateSelectedInput(user.id, tuple(form.notification_ids), remove=False)
    )
    return InboxSummary.model_validate(output.summary)


@router.delete("/selected", response_model=InboxSummary)
@inject
async def delete_selected(
    form: InboxSelectionForm, user: CurrentUser, *, operation: UpdateSelected
) -> InboxSummary:
    output = await operation.execute(
        UpdateSelectedInput(user.id, tuple(form.notification_ids), remove=True)
    )
    return InboxSummary.model_validate(output.summary)
