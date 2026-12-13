from collections.abc import Awaitable

from app.core.observability.logging import get_logger

logger = get_logger(__name__)


async def cleanup_deleted_tokens(operation: Awaitable[object], user_id: int) -> None:
    # Deleted principals cannot authenticate even if Redis entries survive until expiry.
    try:
        await operation
    except Exception:
        logger.exception("Deleted account token cleanup failed (user_id=%s).", user_id)
