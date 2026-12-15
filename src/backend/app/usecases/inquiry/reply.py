from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, errors
from app.injection import inject

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    user_id: int
    role: str
    request_id: str
    body: str


class ReplyToInquiry(InquiryWrite[Input]):
    @transactional
    async def execute(self, data: Input) -> Output:
        change = await self._inquiries.reply(
            data.inquiry_id, data.user_id, data.role, data.request_id, data.body
        )
        return await self._result(change)


@errors("INQUIRY_NOT_FOUND", "INQUIRY_CLOSED", "INQUIRY_THREAD_FULL")
@inject
async def reply(
    inquiry_id: int,
    user_id: int,
    role: str,
    request_id: str,
    body: str,
    *,
    operation: ReplyToInquiry,
    transactions: Transactions,
) -> dict:
    data = Input(inquiry_id, user_id, role, request_id, body)
    result = await transactions.execute(operation, data)
    return result.detail
