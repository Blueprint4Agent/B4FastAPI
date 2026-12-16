from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class InquiryChange:
    detail: dict
    kind: str | None = None
    notify_owner: bool = False
    notify_admins: bool = False


class InquiryModule(Protocol):
    async def page(
        self, owner_id: int | None, page: int, page_size: int, status: str | None
    ) -> tuple[list[dict], int]: ...
    async def detail(self, inquiry_id: int, user_id: int, role: str) -> dict: ...
    async def create(
        self, user_id: int, request_id: str, subject: str, body: str
    ) -> InquiryChange: ...
    async def reply(
        self, inquiry_id: int, user_id: int, role: str, request_id: str, body: str
    ) -> InquiryChange: ...
    async def change_status(self, inquiry_id: int, status: str) -> InquiryChange: ...
    def notices(self, change: InquiryChange, admin_ids: tuple[int, ...]) -> list[dict]: ...
