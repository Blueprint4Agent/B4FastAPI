from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, RootModel

from app.common.events import RealtimeEvent
from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.api_key import APIKeyResponse
from app.routers.openapi import error_responses
from app.routers.sse import sse_frames
from app.usecases.events import stream_events as stream_events_action


class ConnectedPayload(BaseModel):
    user_id: int
    channel: str


class ConnectedEvent(RealtimeEvent):
    type: Literal["connected"]
    payload: ConnectedPayload


class PingEvent(RealtimeEvent):
    type: Literal["ping"]


class APIKeyEventPayload(BaseModel):
    api_key: APIKeyResponse


class APIKeyEvent(RealtimeEvent):
    type: Literal[
        "api_key.created",
        "api_key.status_updated",
        "api_key.deleted",
    ]
    payload: APIKeyEventPayload


class InboxChangedEvent(RealtimeEvent):
    type: Literal["inbox.changed"]


class RealtimeStreamEvent(
    RootModel[
        Annotated[
            ConnectedEvent | PingEvent | APIKeyEvent | InboxChangedEvent,
            Field(discriminator="type"),
        ]
    ]
):
    pass


router = APIRouter()


@router.get(
    "/stream",
    response_class=StreamingResponse,
    responses={
        **error_responses(auth="user"),
        status.HTTP_200_OK: {
            "description": "SSE frames; each data field contains a RealtimeStreamEvent JSON value. "
            "No replay is provided; re-fetch affected resources after reconnecting.",
            "content": {
                "text/event-stream": {
                    "schema": {"type": "string"},
                    "x-sse-event-schema": {"$ref": "#/components/schemas/RealtimeStreamEvent"},
                }
            },
        },
    },
)
async def stream_events(
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
    last_event_id: str | None = Header(
        default=None, description="Accepted for diagnostics only; events are not replayed."
    ),
) -> StreamingResponse:
    stream = stream_events_action(
        is_disconnected=request.is_disconnected,
        user_id=current_user.id,
        last_event_id=last_event_id,
    )
    return StreamingResponse(
        sse_frames(stream),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
