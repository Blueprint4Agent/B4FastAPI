"""Session adapters shared by authentication and session management."""

from collections.abc import Awaitable
from datetime import timedelta

from app.common.providers.redis import get_redis_client
from app.config.runtime import application_config, session_config
from app.core.observability.logging import get_logger
from app.modules.session.domain.token import TokenProvider
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import JwtTokenProvider
from app.modules.session.module import SessionModuleImpl
from app.modules.session.repository import SessionRepository

tokens: TokenProvider = JwtTokenProvider(
    session_config.SECRET_KEY,
    session_config.ALGORITHM,
    timedelta(minutes=session_config.ACCESS_TOKEN_EXPIRE_MINUTES),
)
sessions: SessionRepository = RedisSessionRepository(
    get_redis_client, session_config.REFRESH_TOKEN_EXPIRE_DAYS
)


def cookie_path() -> str:
    return application_config.APP_BASE_PATH + "/"


def cookie_lifetime() -> int:
    return int(timedelta(days=session_config.REFRESH_TOKEN_EXPIRE_DAYS).total_seconds())


session = SessionModuleImpl(sessions, tokens)


logger = get_logger("app.session.cleanup")


async def cleanup_deleted_tokens(operation: Awaitable[object], user_id: int) -> None:
    # Deleted principals cannot authenticate even if Redis entries survive until expiry.
    try:
        await operation
    except Exception:
        logger.exception("Deleted account token cleanup failed (user_id=%s).", user_id)
