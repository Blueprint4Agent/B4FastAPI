from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.common.pagination import PageResponse


class InquiryStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class InquiryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    request_id: UUID
    subject: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=4000)


class InquiryReply(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    request_id: UUID
    body: str = Field(min_length=1, max_length=4000)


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
