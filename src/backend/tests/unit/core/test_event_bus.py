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


def test_publish_after_commit_tolerates_broker_outage():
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
