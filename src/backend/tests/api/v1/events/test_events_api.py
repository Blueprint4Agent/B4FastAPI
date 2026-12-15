import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.http.dependencies.authentication import get_current_user
from app.infrastructure.realtime.events import build_realtime_event
from app.main import register_exception_handlers
from app.routers.common.responses import UserResponse
from app.routers.v1 import events
from app.routers.v1.events import RealtimeStreamEvent

pytestmark = pytest.mark.api_test


async def finite_stream(*, user_id, **kwargs):
    yield (
        build_realtime_event(
            "connected", {"user_id": user_id, "channel": f"realtime:user:{user_id}"}
        ),
        None,
    )


def create_events_test_client(user: UserResponse, with_user_auth: bool = False) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(events.router, prefix="/api/v1/events")
    if with_user_auth:
        app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def test_events_stream_requires_authentication(sample_user: UserResponse):
    """Scenario: events stream denies access without auth dependency."""
    client = create_events_test_client(sample_user)

    # When: stream endpoint is requested without current-user override.
    response = client.get("/api/v1/events/stream")

    # Then: auth guard returns invalid token contract.
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "INVALID_TOKEN"


def test_events_stream_returns_sse_contract(sample_user: UserResponse, monkeypatch):
    """Scenario: events stream returns text/event-stream payload when authenticated."""
    monkeypatch.setattr("app.infrastructure.realtime.provider.stream_user_events", finite_stream)
    client = create_events_test_client(sample_user, with_user_auth=True)

    # When: stream endpoint is requested with injected current user.
    response = client.get("/api/v1/events/stream")

    # Then: SSE transport headers and event framing are returned.
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-store"
    assert "event: connected" in response.text
    assert "data:" in response.text

    data = next(line[6:] for line in response.text.splitlines() if line.startswith("data: "))
    event = RealtimeStreamEvent.model_validate_json(data).root
    assert event.type == "connected"
    assert event.payload.user_id == sample_user.id
