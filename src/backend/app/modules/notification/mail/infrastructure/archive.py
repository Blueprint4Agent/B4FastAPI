import json
from datetime import UTC, datetime

from app.config.runtime import celery_config
from app.infrastructure.redis.interface import HashWriter

from ..domain.mail import MailFailureArchive


class NotificationFailureArchive(MailFailureArchive):
    def __init__(self, writer: HashWriter):
        self._writer = writer
        self._key = f"{celery_config.CELERY_KEY_PREFIX}mail:failures"

    def save(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        record = {
            "task_id": task_id,
            "trace_id": trace_id,
            "message": message,
            "delivery_attempt": delivery_attempt,
            "reason": reason,
            "failed_at": datetime.now(UTC).isoformat(),
        }
        self._writer.put(self._key, task_id, json.dumps(record, separators=(",", ":")))
