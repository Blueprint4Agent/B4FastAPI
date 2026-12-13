from urllib.parse import urlsplit

from app.common.config.runtime import redis_config
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig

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
