from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.directory.interface import DirectoryModule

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
    def __init__(self, inquiries: InquiryModule, directory: DirectoryModule):
        self._inquiries = inquiries
        self._directory = directory

    @transactional
    async def execute(self, data: Input) -> Output:
        items, total = await self._inquiries.page(
            data.owner_id, data.page, data.page_size, data.status
        )
        return Output(
            await with_requesters(self._directory, items), total, data.page, data.page_size
        )
