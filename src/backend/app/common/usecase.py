from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Generic, TypeVar


@dataclass(frozen=True, slots=True)
class BaseInput:
    pass


@dataclass(frozen=True, slots=True)
class BaseOutput:
    pass


InputT = TypeVar("InputT", bound=BaseInput)
OutputT = TypeVar("OutputT", bound=BaseOutput)


class BaseUseCase(ABC, Generic[InputT, OutputT]):
    @abstractmethod
    async def execute(self, data: InputT) -> OutputT: ...

    async def after_commit(self, data: InputT, result: OutputT) -> None:
        """Optional external work, only after a successful relational commit."""


def errors(*codes: str):
    """Declare public failure keys without coupling a workflow to HTTP."""

    def declare(operation):
        operation.error_codes = codes
        return operation

    return declare
