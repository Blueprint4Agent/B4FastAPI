import asyncio
from unittest.mock import AsyncMock

import fakeredis.aioredis
from redis.exceptions import ConnectionError as RedisConnectionError

from app.http.responses.sse import sse_frames
from app.infrastructure.realtime import publisher, stream as sse
from app.infrastructure.realtime.config import RealtimeConfig
from app.infrastructure.realtime.redis import RedisEventBus


def test_stream_and_publisher_share_user_channel():
    """Scenario: one account receives a post-commit notification and releases the subscription."""

    async def scenario():
        # Given: a shared process client without a network connection.
        async with fakeredis.aioredis.FakeRedis(decode_responses=True) as client:
            bus = RedisEventBus(AsyncMock(return_value=client))

            stream = sse_frames(
                sse.stream_user_events(
                    event_bus=bus,
                    realtime_config=RealtimeConfig(),
                    user_id=7,
                    is_disconnected=AsyncMock(return_value=False),
                    last_event_id=None,
                )
            )
            # When: a user subscribes, another user publishes, then the owner publishes.
            try:
                assert "realtime:user:7" in await anext(stream)
                await publisher.publish_user_notification(
                    event_bus=bus, user_id=8, event_type="other"
                )
                await publisher.publish_user_notification(
                    event_bus=bus, user_id=7, event_type="inbox.updated"
                )
                frame = await asyncio.wait_for(anext(stream), timeout=3)
                assert "inbox.updated" in frame and "other" not in frame
            finally:
                await stream.aclose()
            # Then: closing the stream releases the channel.
            assert not await client.pubsub_channels()

    asyncio.run(scenario())


def test_publish_after_commit_tolerates_broker_outage(caplog):
    """Scenario: an offline broker cannot roll back a committed change."""
    # Given: an unreachable broker.
    client = AsyncMock(side_effect=RedisConnectionError("unavailable"))

    bus = RedisEventBus(client)
    # When: the notification is published.
    asyncio.run(
        publisher.publish_user_notification(event_bus=bus, user_id=7, event_type="inbox.updated")
    )
    # Then: the error is contained after one attempt.
    client.assert_awaited_once()
    (record,) = [r for r in caplog.records if r.name == "uvicorn.app.recovery"]
    assert record.levelname == "WARNING" and record.error_code == "REALTIME_PUBLISH_FAILED"
    assert "unavailable" not in record.getMessage()


def test_invalid_event_is_reported_without_leaking_payload_or_closing_stream(caplog):
    """A malformed event is skipped and the next valid event still arrives."""

    async def scenario():
        async with fakeredis.aioredis.FakeRedis(decode_responses=True) as client:
            bus = RedisEventBus(AsyncMock(return_value=client))
            stream = sse.stream_user_events(
                event_bus=bus,
                realtime_config=RealtimeConfig(),
                user_id=7,
                is_disconnected=AsyncMock(return_value=False),
                last_event_id=None,
            )
            try:
                await anext(stream)
                await bus.publish("realtime:user:7", "private-event-payload")
                await publisher.publish_user_notification(
                    event_bus=bus, user_id=7, event_type="inbox.updated"
                )
                event, _ = await asyncio.wait_for(anext(stream), timeout=3)
                assert event.type == "inbox.updated"
            finally:
                await stream.aclose()

    asyncio.run(scenario())
    assert caplog.text.count("REALTIME_DECODE_FAILED") == 1
    assert "private-event-payload" not in caplog.text
