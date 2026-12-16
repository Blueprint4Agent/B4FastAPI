from dataclasses import dataclass
from typing import TypeVar

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.inquiry.interface import InquiryChange, InquiryModule
from app.modules.notification.inbox.interface import InboxModule
from app.modules.user.directory.interface import DirectoryModule


async def with_requesters(directory: DirectoryModule, items: list[dict]) -> list[dict]:
    contacts = await directory.contacts(tuple({item["user_id"] for item in items}))
    result = []
    for item in items:
        fields = item.copy()
        name, email = contacts.get(fields.pop("user_id"), ("", ""))
        result.append(dict(**fields, requester_name=name, requester_email=email))
    return result


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    detail: dict
    recipients: tuple[int, ...] = ()


T = TypeVar("T", bound=BaseInput)


class InquiryWrite(BaseUseCase[T, Output]):
    def __init__(self, inquiries: InquiryModule, directory: DirectoryModule, inbox: InboxModule):
        self._inquiries = inquiries
        self._directory = directory
        self._inbox = inbox

    async def _result(
        self, change: InquiryChange, *, requester: tuple[str, str] | None = None
    ) -> Output:
        admins = await self._directory.active_admin_ids() if change.notify_admins else ()
        notices = self._inquiries.notices(change, admins)
        for notice in notices:
            self._inbox.record(**notice)
        if requester is None:
            (detail,) = await with_requesters(self._directory, [change.detail])
        else:
            detail = dict(change.detail, requester_name=requester[0], requester_email=requester[1])
            detail.pop("user_id")
        return Output(detail, tuple(notice["user_id"] for notice in notices))

    async def after_commit(self, data: T, result: Output) -> None:
        for uid in result.recipients:
            await self._inbox.changed(uid)
