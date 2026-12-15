from collections.abc import Awaitable

from app.common.application import TokenCleanup
from app.core.observability.logging import get_logger

logger = get_logger("app.session.cleanup")


class DeletedTokenCleanup(TokenCleanup):
    async def __call__(self, operation: Awaitable[object], user_id: int) -> None:
        # A deleted principal cannot authenticate even if the Redis entry survives.
        try:
            await operation
        except Exception:
            logger.exception("Deleted account token cleanup failed (user_id=%s).", user_id)
