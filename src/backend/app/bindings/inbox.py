from sqlalchemy.ext.asyncio import AsyncSession

from app.common.providers.database import get_db, transactions
from app.config.runtime import mail_config
from app.core.realtime.domain_events.inbox import InboxRealtimeEventType
from app.core.realtime.publisher import publish_user_notification
from app.modules.inbox.domain.welcome import Welcome
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.inbox.interface import InboxModule
from app.modules.inbox.module import InboxModuleImpl


def welcome_message() -> Welcome:
    return Welcome(mail_config.EMAIL_BRAND_NAME)


async def publish_change(user_id: int) -> None:
    await publish_user_notification(user_id=user_id, event_type=InboxRealtimeEventType.CHANGED)


def inbox(session: AsyncSession | None = None) -> InboxModule:
    """Join an existing producer transaction or use the current workflow session."""
    current = transactions.current_session if session is None else lambda: session
    return InboxModuleImpl(SqlInboxRepository(current, get_db), welcome_message(), publish_change)
