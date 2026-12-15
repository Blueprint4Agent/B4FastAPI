from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, errors
from app.injection import inject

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


@errors("INQUIRY_NOT_FOUND", "INSUFFICIENT_ROLE")
@inject
async def change_status(
    inquiry_id: int,
    status: str,
    *,
    operation: ChangeStatus,
    transactions: Transactions,
) -> dict:
    result = await transactions.execute(operation, Input(inquiry_id, status))
    return result.detail
