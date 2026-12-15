"""Bounded SMTP retries and idempotent failed-mail archival."""

import asyncio
from datetime import UTC, datetime

from celery import Task
from celery.signals import worker_init
from pydantic import BaseModel, Field, FiniteFloat, ValidationError, model_validator

from app.common.providers.mail import mail_transport
from app.config.runtime import celery_config
from app.core.celery.app import celery_app
from app.core.observability.logging import get_logger
from app.core.observability.task_context import get_task_context
from app.injection import inject
from app.modules.notification.domain.mail import (
    MAIL_TASK_NAME,
    MailDelivery,
    MailFailureArchive,
    MailJob,
    MailKind,
    MailOptionsSource,
)

logger = get_logger("app.core.celery.mail")


class MailPayload(BaseModel):
    kind: MailKind
    to_email: str = Field(min_length=1)
    user_name: str
    link: str = ""
    code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    language: str
    created_at: FiniteFloat
    expires_at: FiniteFloat

    @model_validator(mode="after")
    def validate_content(self) -> "MailPayload":
        if self.kind in ("account_deletion", "password_change"):
            if self.code is None:
                raise ValueError("Missing verification code")
        elif not self.link.strip():
            raise ValueError("Missing mail link")
        return self


@inject
def _archive_or_retry(
    task: Task,
    *,
    message: dict[str, object],
    delivery_attempt: int,
    reason: str,
    mail_failure_archive: MailFailureArchive,
) -> None:
    task_id, trace_id = get_task_context()
    try:
        mail_failure_archive.save(
            task_id=task_id,
            trace_id=trace_id,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=reason,
        )
    except OSError:
        logger.warning("Mail failure archive unavailable; retrying archival only.")
        # This phase never invokes SMTP again. A broker publish failure causes
        # Celery Retry to reject/requeue the original unacknowledged delivery.
        raise task.retry(
            kwargs={
                "message": message,
                "delivery_attempt": delivery_attempt,
                "failure_reason": reason,
            },
            countdown=60,
            max_retries=None,
            kwargsrepr="<redacted>",
        ) from None
    logger.error("Mail job archived (reason=%s, attempt=%s).", reason, delivery_attempt)


@celery_app.task(bind=True, name=MAIL_TASK_NAME, max_retries=None)
def send_mail(
    self: Task,
    *,
    message: dict[str, object],
    delivery_attempt: int = 0,
    failure_reason: str | None = None,
) -> None:
    _deliver(
        self, message=message, delivery_attempt=delivery_attempt, failure_reason=failure_reason
    )


@inject
def _deliver(
    self: Task,
    *,
    message: dict[str, object],
    delivery_attempt: int,
    failure_reason: str | None,
    mail_options: MailOptionsSource,
    mail_delivery: MailDelivery,
) -> None:
    if failure_reason is not None:
        _archive_or_retry(
            self, message=message, delivery_attempt=delivery_attempt, reason=failure_reason
        )
        return
    if not mail_options().enabled:
        logger.info("Email job skipped because email integration is disabled.")
        return
    try:
        job = MailPayload.model_validate(message)
    except ValidationError:
        _archive_or_retry(
            self, message=message, delivery_attempt=delivery_attempt, reason="invalid_payload"
        )
        return
    if job.expires_at <= datetime.now(UTC).timestamp():
        _archive_or_retry(
            self, message=message, delivery_attempt=delivery_attempt, reason="expired"
        )
        return
    try:
        asyncio.run(
            mail_delivery.deliver(
                MailJob(
                    kind=job.kind,
                    to_email=job.to_email,
                    user_name=job.user_name,
                    language=job.language,
                    link=job.link,
                    code=job.code,
                )
            )
        )
    except Exception as error:
        if delivery_attempt < max(0, celery_config.EMAIL_QUEUE_MAX_RETRIES):
            logger.warning("Mail delivery retry scheduled (attempt=%s).", delivery_attempt + 1)
            raise self.retry(
                kwargs={"message": message, "delivery_attempt": delivery_attempt + 1},
                countdown=max(0, celery_config.EMAIL_QUEUE_RETRY_DELAY_SECONDS),
                kwargsrepr="<redacted>",
            ) from None
        _archive_or_retry(
            self,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=type(error).__name__,
        )


@worker_init.connect
def initialize_mail_worker(**kwargs: object) -> None:
    """Validate SMTP once before worker pool creation, not inside each task."""
    try:
        asyncio.run(mail_transport.initialize())
    except Exception as error:
        raise SystemExit("Celery mail worker SMTP initialization failed.") from error
