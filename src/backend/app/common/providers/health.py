from app.common.health import DependencyCheck, DependencyProbe
from app.infrastructure.database.interface import OpenSession
from app.infrastructure.observability.health import check_dependencies
from app.infrastructure.redis.interface import RedisSource


class SystemDependencies(DependencyProbe):
    def __init__(self, open_session: OpenSession, redis: RedisSource):
        self._open_session = open_session
        self._redis = redis

    async def __call__(self) -> dict[str, DependencyCheck]:
        return await check_dependencies(self._open_session, self._redis)
