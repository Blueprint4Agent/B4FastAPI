from redis import Redis
from redis.exceptions import RedisError

from .interface import HashWriter


class RedisHashWriter(HashWriter):
    """Open a synchronous connection only in the worker executing the write."""

    def __init__(self, url: str):
        self._url = url

    def put(self, key: str, field: str, value: str) -> None:
        try:
            with Redis.from_url(self._url, socket_connect_timeout=5, socket_timeout=5) as client:
                client.hset(key, field, value)
        except RedisError as error:
            raise OSError("Hash storage unavailable") from error
