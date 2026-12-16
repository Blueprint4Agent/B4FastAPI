import base64
import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

from cryptography.fernet import Fernet
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.runtime import session_config
from app.infrastructure.database.interface import CurrentSession, OpenSession

from ..domain.outbox import DeliveryClaim, Notice
from ..domain.policy import OutboxPolicy
from ..exceptions import OutboxStorageError
from ..repository import NotificationRepository
from .schema import NotificationRow


def outbox_cipher(secret: str) -> Fernet:
    return Fernet(
        base64.urlsafe_b64encode(
            hashlib.sha256(b"mail-notification-v1:" + secret.encode()).digest()
        )
    )


def notification_id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class SqlNotificationRepository(NotificationRepository):
    def __init__(
        self,
        session: CurrentSession,
        open_session: OpenSession,
    ):
        self._session = session
        self._open_session = open_session
        self._cipher = outbox_cipher(session_config.SECRET_KEY)

    @asynccontextmanager
    async def _connection(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self._open_session() as db:
                yield db
        except SQLAlchemyError as error:
            raise OutboxStorageError("Notification storage unavailable.") from error

    def _row(self, notice: Notice) -> NotificationRow:
        now = datetime.now(UTC)
        return NotificationRow(
            id=notification_id(notice.key),
            kind=notice.kind,
            payload=self._cipher.encrypt(json.dumps(notice.recipient()).encode()).decode(),
            state="pending",
            attempts=0,
            available_at=now,
            expires_at=now + OutboxPolicy.RETENTION,
        )

    def record(self, notice: Notice) -> None:
        self._session().add(self._row(notice))

    async def enqueue(self, notice: Notice, previous_key: str | None) -> bool:
        async with self._connection() as db:
            if previous_key and await db.scalar(
                select(NotificationRow.id).where(
                    NotificationRow.id == notification_id(previous_key)
                )
            ):
                return False
            row = self._row(notice)
            key = row.id
            db.add(row)
            try:
                await db.commit()
            except IntegrityError:
                await db.rollback()
                if await db.get(NotificationRow, key) is None:
                    raise
            # A duplicate may be the retry of a committed insert whose wake-up was lost.
            return True

    def recipient(self, claim: DeliveryClaim) -> dict[str, str]:
        payload = json.loads(self._cipher.decrypt(claim.payload.encode()))
        payload.setdefault("name", "")
        payload.setdefault("plan", "")
        return payload

    async def claim(self) -> DeliveryClaim | None:
        now = datetime.now(UTC)
        async with self._connection() as db:
            # Expired recipient data is removed even from exhausted/disabled jobs.
            await db.execute(
                update(NotificationRow)
                .where(NotificationRow.expires_at <= now, NotificationRow.payload.is_not(None))
                .values(payload=None, state="expired", lease=None, leased_until=None)
            )
            # A process can die before finish(); abandoned claims still consume the budget.
            await db.execute(
                update(NotificationRow)
                .where(
                    NotificationRow.payload.is_not(None),
                    NotificationRow.attempts >= OutboxPolicy.MAX_ATTEMPTS,
                    or_(
                        NotificationRow.state == "pending",
                        (NotificationRow.state == "sending") & (NotificationRow.leased_until < now),
                    ),
                )
                .values(state="failed", error="delivery_unconfirmed", lease=None, leased_until=None)
            )
            eligible = (
                NotificationRow.payload.is_not(None),
                NotificationRow.attempts < OutboxPolicy.MAX_ATTEMPTS,
                NotificationRow.available_at <= now,
                or_(
                    NotificationRow.state == "pending",
                    (NotificationRow.state == "sending") & (NotificationRow.leased_until < now),
                ),
            )
            key = await db.scalar(
                select(NotificationRow.id)
                .where(*eligible)
                .order_by(NotificationRow.available_at)
                .limit(1)
            )
            if not key:
                await db.commit()
                return None
            lease = str(uuid4())
            result = await db.execute(
                update(NotificationRow)
                .where(NotificationRow.id == key, *eligible)
                .values(
                    state="sending",
                    lease=lease,
                    leased_until=now + OutboxPolicy.LEASE,
                    attempts=NotificationRow.attempts + 1,
                )
            )
            # Capture this lease before another worker can reclaim the row.
            claim = None
            if result.rowcount:
                row = await db.get(NotificationRow, key)
                claim = DeliveryClaim(key, row.kind, row.attempts, lease, row.payload)
            await db.commit()
            return claim

    async def failures(self, limit: int) -> list[dict]:
        """Operator metadata only: never load or expose encrypted recipient data."""
        async with self._connection() as db:
            rows = await db.execute(
                select(
                    NotificationRow.id,
                    NotificationRow.kind,
                    NotificationRow.state,
                    NotificationRow.attempts,
                    NotificationRow.error,
                    NotificationRow.expires_at,
                )
                .where(NotificationRow.state.in_(("failed", "expired")))
                .order_by(NotificationRow.expires_at.desc(), NotificationRow.id)
                .limit(limit)
            )
            return [dict(row._mapping) for row in rows]

    async def retry(self, key: str) -> bool:
        """Explicit operator recovery; never extend retention or revive sent/expired jobs."""
        now = datetime.now(UTC)
        async with self._connection() as db:
            result = await db.execute(
                update(NotificationRow)
                .where(
                    NotificationRow.id == key,
                    NotificationRow.state == "failed",
                    NotificationRow.payload.is_not(None),
                    NotificationRow.expires_at > now,
                )
                .values(
                    state="pending",
                    attempts=0,
                    available_at=now,
                    lease=None,
                    leased_until=None,
                    error=None,
                )
            )
            await db.commit()
            return bool(result.rowcount)

    async def finish(self, row: DeliveryClaim, *, state: str, error: str | None = None) -> None:
        values = dict(
            state=state,
            lease=None,
            leased_until=None,
            error=error,
            available_at=datetime.now(UTC) + OutboxPolicy.backoff(row.attempts),
        )
        if state in ("sent", "skipped"):
            values["payload"] = None
        async with self._connection() as db:
            await db.execute(
                update(NotificationRow)
                .where(NotificationRow.id == row.id, NotificationRow.lease == row.lease)
                .values(**values)
            )
            await db.commit()
