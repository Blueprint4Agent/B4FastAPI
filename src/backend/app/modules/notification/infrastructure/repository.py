import base64
import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal

from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification

from ..repository import NotificationRepository

NotificationKind = Literal["subscription_started", "plan_changed", "account_deleted"]


def outbox_cipher(secret: str) -> Fernet:
    return Fernet(
        base64.urlsafe_b64encode(
            hashlib.sha256(b"mail-notification-v1:" + secret.encode()).digest()
        )
    )


def build_notification(
    secret: str,
    key: str,
    kind: NotificationKind,
    *,
    email: str,
    name: str = "",
    language: str = "en",
    plan: str = "",
) -> Notification:
    now = datetime.now(UTC)
    recipient = dict(email=email, language=language)
    if kind != "account_deleted":
        recipient.update(name=name, plan=plan)
    payload = outbox_cipher(secret).encrypt(json.dumps(recipient).encode()).decode()
    return Notification(
        id=hashlib.sha256(key.encode()).hexdigest(),
        kind=kind,
        payload=payload,
        state="pending",
        attempts=0,
        available_at=now,
        expires_at=now + timedelta(hours=72),
    )


class SqlNotificationRepository(NotificationRepository):
    def __init__(self, session: Callable[[], AsyncSession], secret: str):
        self._session = session
        self._secret = secret

    def record_deletion(self, user_id: int, email: str, language: str) -> None:
        row = build_notification(
            self._secret,
            f"account-deleted:{user_id}",
            "account_deleted",
            email=email,
            language=language,
        )
        self._session().add(row)
