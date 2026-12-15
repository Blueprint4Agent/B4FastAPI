from dataclasses import dataclass

from app.common.usecase import BaseInput, errors
from app.injection import transactional

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    user_id: int
    role: str
    request_id: str
    body: str


@errors("INQUIRY_NOT_FOUND", "INQUIRY_CLOSED", "INQUIRY_THREAD_FULL")
class ReplyToInquiry(InquiryWrite[Input]):
    @transactional
    async def execute(self, data: Input) -> Output:
        change = await self._inquiries.reply(
            data.inquiry_id, data.user_id, data.role, data.request_id, data.body
        )
        return await self._result(change)
