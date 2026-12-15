from collections.abc import AsyncGenerator, Awaitable, Callable
from dataclasses import dataclass

from app.common.events import StreamItem
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.infrastructure.realtime.interface import EventStream


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    is_disconnected: Callable[[], Awaitable[bool]]
    last_event_id: str | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    stream: AsyncGenerator[StreamItem]


class StreamEvents(BaseUseCase[Input, Output]):
    def __init__(self, stream: EventStream):
        self._stream = stream

    async def execute(self, data: Input) -> Output:
        return Output(
            self._stream(
                user_id=data.user_id,
                is_disconnected=data.is_disconnected,
                last_event_id=data.last_event_id,
            )
        )
