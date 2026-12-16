from dataclasses import dataclass

from app.common.domain.directory import DirectoryPage
from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.identity.interface import IdentityModule
from app.modules.user.directory.exceptions import DirectoryFailed
from app.modules.user.directory.interface import DirectoryModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    page: int
    page_size: int
    search: str
    role: str | None
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: DirectoryPage


class ListUsers(BaseUseCase[Input, Output]):
    def __init__(self, directory: DirectoryModule, identities: IdentityModule):
        self._directory = directory
        self._identities = identities

    @operation_failure(DirectoryFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        page = await self._directory.directory(
            data.page, data.page_size, data.search, data.role, data.is_active
        )
        details = await self._identities.login_summary(tuple(item["id"] for item in page["items"]))
        for item in page["items"]:
            item.update(details[item["id"]])
        return Output(page)
