from functools import cache
from urllib.parse import urlsplit

from app.config.runtime import celery_config, redis_config
from app.infrastructure.realtime.interface import EventBus
from app.infrastructure.realtime.redis import RedisEventBus
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig
from app.infrastructure.redis.hash_writer import RedisHashWriter
from app.infrastructure.redis.interface import HashWriter, RedisSource

# Worker archives must use the broker database even when the API cache is in memory.
broker_hash_writer: HashWriter = RedisHashWriter(celery_config.celery_broker_url)

redis_manager = RedisClient(
    lambda: RedisConfig(redis_config.REDIS_URL, redis_config.REDIS_IN_MEMORY)
)


def cache_connection() -> tuple[bool, str | None, int | None]:
    cache_host, cache_port = None, None
    if not redis_config.REDIS_IN_MEMORY:
        try:
            redis_url = urlsplit(redis_config.REDIS_URL)
            if redis_url.scheme in {"redis", "rediss"}:
                cache_host, cache_port = redis_url.hostname, redis_url.port or 6379
        except ValueError:
            pass  # Failed connectivity is reported without returning malformed secrets.
    return redis_config.REDIS_IN_MEMORY, cache_host, cache_port


async def get_redis_client():
    return await redis_manager.get_client()


event_bus: EventBus = RedisEventBus(get_redis_client)


@cache
def provide_redis_source() -> RedisSource:
    return get_redis_client


@cache
def provide_hash_writer() -> HashWriter:
    return broker_hash_writer
