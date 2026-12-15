import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OutboxPolicy:
    email_enabled: bool
    billing_enabled: bool

    BATCH_SIZE = 10
    MAX_ATTEMPTS = 5
    LEASE = timedelta(minutes=5)
    RETENTION = timedelta(hours=72)

    def can_deliver(self, kind: str) -> bool:
        return self.email_enabled and (kind == "account_deleted" or self.billing_enabled)

    @classmethod
    def failure_state(cls, attempts: int) -> str:
        return "pending" if attempts < cls.MAX_ATTEMPTS else "failed"

    @staticmethod
    def backoff(attempts: int) -> timedelta:
        return timedelta(minutes=min(30, 2**attempts))

    @staticmethod
    def validate_limit(limit: int) -> None:
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")

    def validate_retry(self, key: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("Use a 64-character notification ID from the failure list.")
        if not self.email_enabled:
            raise ValueError("Email must be enabled before retrying a notification.")


class DeliveryPolicy(Protocol):
    @property
    def email_enabled(self) -> bool: ...
    @property
    def BATCH_SIZE(self) -> int: ...
    def can_deliver(self, kind: str) -> bool: ...
    def failure_state(self, attempts: int) -> str: ...
    def validate_limit(self, limit: int) -> None: ...
    def validate_retry(self, key: str) -> None: ...
