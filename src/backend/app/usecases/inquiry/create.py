from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, errors
from app.injection import inject
from app.modules.inbox.interface import InboxModule
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.interface import UserChangeModule

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    subject: str
    body: str


class CreateInquiry(InquiryWrite[Input]):
    def __init__(self, inquiries: InquiryModule, users: UserChangeModule, inbox: InboxModule):
        super().__init__(inquiries, users, inbox)

    @transactional
    async def execute(self, data: Input) -> Output:
        owner = await self._users.active_account(data.user_id)
        change = await self._inquiries.create(
            data.user_id, data.request_id, data.subject, data.body
        )
        return await self._result(change, requester=(owner.name, owner.email))


@errors("USER_NOT_FOUND")
@inject
async def create(
    user_id: int,
    request_id: str,
    subject: str,
    body: str,
    *,
    operation: CreateInquiry,
    transactions: Transactions,
) -> dict:
    data = Input(user_id, request_id, subject, body)
    result = await transactions.execute(operation, data)
    return result.detail
