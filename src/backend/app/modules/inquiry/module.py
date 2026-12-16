from dataclasses import asdict, replace
from datetime import UTC, datetime

from .domain.entity import Thread
from .domain.policy import InquiryPolicy
from .domain.text import InquiryBody, InquirySubject
from .exceptions import InquiryNotFound
from .interface import InquiryChange, InquiryModule
from .repository import InquiryRepository


class InquiryModuleImpl(InquiryModule):
    def __init__(self, repository: InquiryRepository):
        self._repository = repository

    async def page(
        self, owner_id: int | None, page: int, page_size: int, status: str | None
    ) -> tuple[list[dict], int]:
        rows, total = await self._repository.page(owner_id, page, page_size, status)
        return [asdict(row) for row in rows], total

    async def _get(
        self, inquiry_id: int, owner_id: int | None, *, for_change: bool = False
    ) -> Thread:
        thread = await self._repository.find(inquiry_id, owner_id, for_change=for_change)
        if thread is None:
            raise InquiryNotFound()
        return thread

    async def _detail(self, thread: Thread) -> dict:
        return {**asdict(thread), "messages": await self._repository.messages(thread.id)}

    async def detail(self, inquiry_id: int, user_id: int, role: str) -> dict:
        thread = await self._get(inquiry_id, InquiryPolicy.owner_filter(user_id, role))
        return await self._detail(thread)

    async def create(self, user_id: int, request_id: str, subject: str, body: str) -> InquiryChange:
        title = InquirySubject(subject)
        message = InquiryBody(body)
        prior = await self._repository.find_request(user_id, request_id)
        if prior:
            return InquiryChange(await self._detail(prior))
        thread = await self._repository.create(user_id, request_id, title.value)
        await self._repository.add_message(thread.id, user_id, "user", request_id, message.value)
        return InquiryChange(
            await self._detail(thread), "inquiry_received", notify_owner=True, notify_admins=True
        )

    async def reply(
        self, inquiry_id: int, user_id: int, role: str, request_id: str, body: str
    ) -> InquiryChange:
        message = InquiryBody(body)
        owner = InquiryPolicy.owner_filter(user_id, role)
        thread = await self._get(inquiry_id, owner, for_change=True)
        if await self._repository.has_message(thread.id, request_id):
            return InquiryChange(await self._detail(thread))
        InquiryPolicy.check_reply(thread, await self._repository.message_count(thread.id))
        admin = role == "admin"
        await self._repository.add_message(
            thread.id, user_id, "admin" if admin else "user", request_id, message.value
        )
        thread = replace(thread, updated_at=datetime.now(UTC))
        await self._repository.save(thread)
        return InquiryChange(
            await self._detail(thread), "inquiry_reply", notify_owner=admin, notify_admins=not admin
        )

    async def change_status(self, inquiry_id: int, status: str) -> InquiryChange:
        thread = await self._get(inquiry_id, None, for_change=True)
        if thread.status == status:
            return InquiryChange(await self._detail(thread))
        thread = replace(thread, status=status, updated_at=datetime.now(UTC))
        await self._repository.save(thread)
        return InquiryChange(await self._detail(thread), "inquiry_status", notify_owner=True)

    def notices(self, change: InquiryChange, admin_ids: tuple[int, ...]) -> list[dict]:
        if not change.kind:
            return []
        owner = change.detail["user_id"]
        recipients = set(admin_ids) if change.notify_admins else set()
        if change.notify_owner:
            recipients.add(owner)
        return [
            dict(
                user_id=uid,
                kind=change.kind,
                title="Support request updated",
                body=change.detail["subject"],
                action_path=InquiryPolicy.action_path(change.detail["id"], owner=uid == owner),
            )
            for uid in sorted(recipients)
        ]
