from dataclasses import dataclass

from app.common.transaction import transactional
from app.common.usecase import BaseInput

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    subject: str
    body: str


class CreateInquiry(InquiryWrite[Input]):
    @transactional
    async def execute(self, data: Input) -> Output:
        owner = await self._users.active_account(data.user_id)
        change = await self._inquiries.create(
            data.user_id, data.request_id, data.subject, data.body
        )
        return await self._result(change, requester=(owner.name, owner.email))
