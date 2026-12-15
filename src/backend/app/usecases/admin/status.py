from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.interface import AdminModule
from app.modules.billing.interface import BillingModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class GetStatus(BaseUseCase[Input, Output]):
    def __init__(
        self, admin: AdminModule, billing: BillingModule, probe: Callable[[], Awaitable[None]]
    ):
        self._probe = probe
        self._admin = admin
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        config = self._billing.config()
        return Output(
            await self._admin.status(
                enabled=config.enabled, live=config.livemode, billing_probe=self._probe
            )
        )
