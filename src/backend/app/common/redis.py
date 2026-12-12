from app.core.config.settings import SETTINGS
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig

redis_manager = RedisClient(lambda: RedisConfig(SETTINGS.REDIS_URL, SETTINGS.REDIS_IN_MEMORY))
