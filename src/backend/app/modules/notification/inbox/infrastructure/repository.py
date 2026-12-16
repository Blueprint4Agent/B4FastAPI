import hashlib
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.config.runtime import mail_config
from app.infrastructure.database.interface import CurrentSession, OpenSession

from ..domain.message import Message
from ..domain.welcome import Welcome, WelcomeMessage
from ..repository import InboxRepository
from .schema import InboxRow


def _visible(user_id: int):
    return InboxRow.user_id == user_id, InboxRow.deleted_at.is_(None)


def _items():
    return select(
        InboxRow.id,
        InboxRow.kind,
        InboxRow.title,
        InboxRow.body,
        InboxRow.action_path,
        InboxRow.created_at,
        InboxRow.read_at,
    )


def _row(user_id: int, message: Message, delivery_key: str | None = None) -> InboxRow:
    return InboxRow(
        user_id=user_id,
        kind=message.kind,
        title=message.title,
        body=message.body,
        action_path=message.action_path,
        delivery_key=delivery_key,
    )


class SqlInboxRepository(InboxRepository):
    def __init__(
        self,
        session: CurrentSession,
        open_session: OpenSession,
    ):
        self._session = session
        self._open_session = open_session

    def add(self, user_id: int, message: Message) -> None:
        self._session().add(_row(user_id, message))

    async def deliver(self, user_id: int, key: str, message: Message) -> bool:
        """Commit the webhook reservation before emitting its best-effort refresh."""
        digest = hashlib.sha256(f"{user_id}:{key}".encode()).hexdigest()
        async with self._open_session() as db:
            db.add(_row(user_id, message, digest))
            try:
                await db.commit()
            except IntegrityError:
                await db.rollback()
                if (
                    await db.scalar(select(InboxRow.id).where(InboxRow.delivery_key == digest))
                    is not None
                ):
                    return False
                raise
        return True

    async def summary(self, user_id: int) -> tuple[int, int]:
        query = select(
            func.count().filter(InboxRow.read_at.is_(None)), func.max(InboxRow.id)
        ).where(*_visible(user_id))
        unread, latest = (await self._session().execute(query)).one()
        return unread, latest or 0

    async def items(
        self, user_id: int, page: int, page_size: int, unread_only: bool
    ) -> tuple[list[dict], int]:
        filters = list(_visible(user_id))
        if unread_only:
            filters.append(InboxRow.read_at.is_(None))
        db = self._session()
        total = await db.scalar(select(func.count()).select_from(InboxRow).where(*filters))
        rows = await db.execute(
            _items()
            .where(*filters)
            .order_by(InboxRow.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [dict(row) for row in rows.mappings()], total or 0

    async def read(self, user_id: int, notification_id: int) -> dict | None:
        db = self._session()
        filters = (*_visible(user_id), InboxRow.id == notification_id)
        await db.execute(
            update(InboxRow)
            .where(*filters, InboxRow.read_at.is_(None))
            .values(read_at=datetime.now(UTC))
        )
        row = (await db.execute(_items().where(*filters))).mappings().one_or_none()
        return dict(row) if row is not None else None

    async def read_all(self, user_id: int, through_id: int) -> None:
        await self._session().execute(
            update(InboxRow)
            .where(*_visible(user_id), InboxRow.id <= through_id, InboxRow.read_at.is_(None))
            .values(read_at=datetime.now(UTC))
        )

    async def update_selected(
        self, user_id: int, notification_ids: tuple[int, ...], *, remove: bool
    ) -> None:
        query = update(InboxRow).where(*_visible(user_id), InboxRow.id.in_(notification_ids))
        if remove:
            query = query.values(deleted_at=datetime.now(UTC), title="", body="", action_path=None)
        else:
            query = query.where(InboxRow.read_at.is_(None)).values(read_at=datetime.now(UTC))
        await self._session().execute(query)


def provide_welcome() -> WelcomeMessage:
    return Welcome(mail_config.EMAIL_BRAND_NAME)
