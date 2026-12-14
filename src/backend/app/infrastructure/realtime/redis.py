from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from redis.asyncio import Redis
from redis.exceptions import RedisError

from .interface import EventBus, Receive


class RedisEventBus(EventBus):
    def __init__(self, client: Callable[[], Awaitable[Redis]]):
        self._client = client

    async def publish(self, channel: str, message: str) -> None:
        try:
            client = await self._client()
            await client.publish(channel, message)
        except RedisError as error:
            raise OSError("Event publication failed") from error

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[Receive]:
        client = await self._client()
        async with client.pubsub() as subscription:
            await subscription.subscribe(channel)

            async def receive(timeout: float) -> str | None:
                message = await subscription.get_message(
                    ignore_subscribe_messages=True, timeout=timeout
                )
                data = message.get("data") if message else None
                return data if isinstance(data, str) else None

            try:
                yield receive
            finally:
                await subscription.unsubscribe(channel)
