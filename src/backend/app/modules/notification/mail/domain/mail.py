from typing import Protocol


class MailFailureArchive(Protocol):
    def save(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        """Store one terminal failure per task. Raise OSError on storage failure."""
        ...
