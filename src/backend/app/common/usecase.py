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
    def before_execute(self, data: InputT) -> OutputT | None:
        """Check access before opening a transaction. Return an output to skip it."""
        return None

    @abstractmethod
    async def execute(self, data: InputT) -> OutputT: ...

    async def after_commit(self, data: InputT, result: OutputT) -> None:
        """Optional external work, only after a successful relational commit."""
