from collections.abc import AsyncGenerator
from contextlib import aclosing

from app.common.events import RealtimeEvent, StreamItem


def encode_sse_event(event: RealtimeEvent, *, retry_millis: int | None = None) -> str:
    lines: list[str] = []
    if retry_millis is not None:
        lines.append(f"retry: {retry_millis}")
    lines.append(f"id: {event.id}")
    lines.append(f"event: {event.type}")
    lines.append(f"data: {event.model_dump_json()}")
    return "\n".join(lines) + "\n\n"


async def sse_frames(stream: AsyncGenerator[StreamItem]) -> AsyncGenerator[str]:
    async with aclosing(stream):
        async for event, retry in stream:
            yield encode_sse_event(event, retry_millis=retry)
