from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseUseCase
from app.injection import transactional
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.directory.interface import DirectoryModule

from .workflow import Output, with_requesters


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    user_id: int
    role: str


class GetInquiry(BaseUseCase[Input, Output]):
    def __init__(self, inquiries: InquiryModule, directory: DirectoryModule):
        self._inquiries = inquiries
        self._directory = directory

    @transactional
    async def execute(self, data: Input) -> Output:
        item = await self._inquiries.detail(data.inquiry_id, data.user_id, data.role)
        (detail,) = await with_requesters(self._directory, [item])
        return Output(detail)
