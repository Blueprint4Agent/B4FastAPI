from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseUseCase, errors
from app.injection import transactional
from app.modules.inquiry.interface import InquiryModule
from app.modules.user.interface import UserModule

from .workflow import Output, with_requesters


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    inquiry_id: int
    user_id: int
    role: str


@errors("INQUIRY_NOT_FOUND")
class GetInquiry(BaseUseCase[Input, Output]):
    def __init__(self, inquiries: InquiryModule, users: UserModule):
        self._inquiries = inquiries
        self._users = users

    @transactional
    async def execute(self, data: Input) -> Output:
        item = await self._inquiries.detail(data.inquiry_id, data.user_id, data.role)
        (detail,) = await with_requesters(self._users, [item])
        return Output(detail)
