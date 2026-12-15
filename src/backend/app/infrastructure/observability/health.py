import asyncio
from collections.abc import Awaitable, Callable
from functools import partial
from time import perf_counter

from sqlalchemy import text

from app.infrastructure.database.interface import OpenSession
from app.infrastructure.observability.interface import DependencyCheck
from app.infrastructure.redis.interface import RedisSource


async def check_database(open_session: OpenSession) -> str:
    async with open_session() as session:
        await session.execute(text("SELECT 1"))
    return "ok"


async def check_redis(source: RedisSource) -> str:
    redis = await source()
    await redis.ping()
    return "ok"


PROBE_TIMEOUT_SECONDS = 2.0


async def check_dependencies(
    open_session: OpenSession, redis: RedisSource
) -> dict[str, DependencyCheck]:
    async def measure(probe: Callable[[], Awaitable[str]]) -> DependencyCheck:
        started = perf_counter()
        try:
            result = await asyncio.wait_for(probe(), timeout=PROBE_TIMEOUT_SECONDS)
            status = "ok" if result == "ok" else "failed"
        except TimeoutError:
            status = "timeout"
        except Exception:
            status = "failed"
        return DependencyCheck(
            status=status, latency_ms=round((perf_counter() - started) * 1000, 1)
        )

    database, redis = await asyncio.gather(
        measure(partial(check_database, open_session)), measure(partial(check_redis, redis))
    )
    return {"database": database, "redis": redis}
