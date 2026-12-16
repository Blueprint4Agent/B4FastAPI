from dataclasses import dataclass

from app.common.usecase import BaseInput
from app.injection import transactional
from app.modules.inquiry.interface import InquiryModule
from app.modules.notification.inbox.interface import InboxModule
from app.modules.user.account.interface import AccountChangeModule
from app.modules.user.directory.interface import DirectoryModule

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    subject: str
    body: str


class CreateInquiry(InquiryWrite[Input]):
    def __init__(
        self,
        inquiries: InquiryModule,
        accounts: AccountChangeModule,
        directory: DirectoryModule,
        inbox: InboxModule,
    ):
        super().__init__(inquiries, directory, inbox)
        self._accounts = accounts

    @transactional
    async def execute(self, data: Input) -> Output:
        owner = await self._accounts.active_account(data.user_id)
        change = await self._inquiries.create(
            data.user_id, data.request_id, data.subject, data.body
        )
        return await self._result(change, requester=(owner.name, owner.email))
