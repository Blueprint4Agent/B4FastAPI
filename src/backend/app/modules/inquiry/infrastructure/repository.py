from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.interface import CurrentSession

from ..domain.entity import Thread
from ..repository import InquiryRepository
from .schema import InquiryMessageRow as Message, InquiryRow as Row


def _thread(row: Row) -> Thread:
    return Thread(row.id, row.user_id, row.subject, row.status, row.created_at, row.updated_at)


class SqlInquiryRepository(InquiryRepository):
    def __init__(self, session: CurrentSession):
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def page(
        self, owner_id: int | None, page: int, page_size: int, status: str | None
    ) -> tuple[list[Thread], int]:
        filters = []
        if owner_id is not None:
            filters.append(Row.user_id == owner_id)
        if status:
            filters.append(Row.status == status)
        total = await self._db.scalar(select(func.count()).select_from(Row).where(*filters))
        rows = await self._db.scalars(
            select(Row)
            .where(*filters)
            .order_by(Row.updated_at.desc(), Row.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [_thread(row) for row in rows], total or 0

    async def find(
        self, inquiry_id: int, owner_id: int | None, *, for_change: bool
    ) -> Thread | None:
        query = select(Row).where(Row.id == inquiry_id)
        if owner_id is not None:
            query = query.where(Row.user_id == owner_id)
        if for_change:
            if self._db.get_bind().dialect.name == "sqlite":
                await self._db.execute(text("BEGIN IMMEDIATE"))
            else:
                query = query.with_for_update()
        row = await self._db.scalar(query)
        return _thread(row) if row else None

    async def find_request(self, user_id: int, request_id: str) -> Thread | None:
        row = await self._db.scalar(
            select(Row).where(Row.user_id == user_id, Row.request_id == request_id)
        )
        return _thread(row) if row else None

    async def create(self, user_id: int, request_id: str, subject: str) -> Thread:
        row = Row(user_id=user_id, request_id=request_id, subject=subject)
        self._db.add(row)
        await self._db.flush()
        return _thread(row)

    async def messages(self, inquiry_id: int) -> list[dict]:
        rows = await self._db.execute(
            select(Message.id, Message.author_role, Message.body, Message.created_at)
            .where(Message.inquiry_id == inquiry_id)
            .order_by(Message.id)
        )
        return [dict(row) for row in rows.mappings()]

    async def has_message(self, inquiry_id: int, request_id: str) -> bool:
        return (
            await self._db.scalar(
                select(Message.id).where(
                    Message.inquiry_id == inquiry_id, Message.request_id == request_id
                )
            )
            is not None
        )

    async def message_count(self, inquiry_id: int) -> int:
        return (
            await self._db.scalar(
                select(func.count()).select_from(Message).where(Message.inquiry_id == inquiry_id)
            )
            or 0
        )

    async def add_message(
        self, inquiry_id: int, user_id: int, role: str, request_id: str, body: str
    ) -> None:
        self._db.add(
            Message(
                inquiry_id=inquiry_id,
                author_id=user_id,
                author_role=role,
                request_id=request_id,
                body=body,
            )
        )
        await self._db.flush()

    async def save(self, thread: Thread) -> None:
        await self._db.execute(
            update(Row)
            .where(Row.id == thread.id)
            .values(status=thread.status, updated_at=thread.updated_at)
        )
