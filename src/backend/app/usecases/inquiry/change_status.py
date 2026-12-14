from dataclasses import dataclass

from app.common.transaction import transactional
from app.common.usecase import BaseInput

from .workflow import InquiryWrite, Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    status: str


class ChangeStatus(InquiryWrite[Input]):
    @transactional
    async def execute(self, data: Input) -> Output:
        change = await self._inquiries.change_status(data.inquiry_id, data.status)
        return await self._result(change)
