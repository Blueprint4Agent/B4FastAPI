from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.common.pagination import PageResponse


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
