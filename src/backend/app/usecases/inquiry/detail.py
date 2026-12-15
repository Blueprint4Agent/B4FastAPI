from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseUseCase, errors
from app.injection import inject
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.interface import UserModule

from .workflow import Output, with_requesters


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    user_id: int
    role: str


class GetInquiry(BaseUseCase[Input, Output]):
    def __init__(self, inquiries: InquiryModule, users: UserModule):
        self._inquiries = inquiries
        self._users = users

    @transactional
    async def execute(self, data: Input) -> Output:
        item = await self._inquiries.detail(data.inquiry_id, data.user_id, data.role)
        (detail,) = await with_requesters(self._users, [item])
        return Output(detail)


@errors("INQUIRY_NOT_FOUND")
@inject
async def detail(
    inquiry_id: int,
    user_id: int,
    role: str,
    *,
    operation: GetInquiry,
    transactions: Transactions,
) -> dict:
    result = await transactions.execute(operation, Input(inquiry_id, user_id, role))
    return result.detail
