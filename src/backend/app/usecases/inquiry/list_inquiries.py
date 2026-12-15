from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.interface import UserModule

from .workflow import with_requesters


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    owner_id: int | None
    page: int
    page_size: int
    status: str | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    items: list[dict]
    total: int
    page: int
    page_size: int


class ListInquiries(BaseUseCase[Input, Output]):
    def __init__(self, inquiries: InquiryModule, users: UserModule):
        self._inquiries = inquiries
        self._users = users

    @transactional
    async def execute(self, data: Input) -> Output:
        items, total = await self._inquiries.page(
            data.owner_id, data.page, data.page_size, data.status
        )
        return Output(await with_requesters(self._users, items), total, data.page, data.page_size)


@inject
async def list_own(
    user_id: int,
    page: int,
    page_size: int,
    status: str | None,
    *,
    operation: ListInquiries,
    transactions: Transactions,
) -> Output:
    return await transactions.execute(operation, Input(user_id, page, page_size, status))


@errors("INSUFFICIENT_ROLE")
@inject
async def list_all(
    page: int,
    page_size: int,
    status: str | None,
    *,
    operation: ListInquiries,
    transactions: Transactions,
) -> Output:
    return await transactions.execute(operation, Input(None, page, page_size, status))
