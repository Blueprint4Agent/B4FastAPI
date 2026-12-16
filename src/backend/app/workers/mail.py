"""Bounded SMTP retries and idempotent failed-mail archival."""

import asyncio

from celery import Task
from celery.signals import worker_init
from pydantic import BaseModel, Field, FiniteFloat, ValidationError, model_validator

from app.common.logging import get_logger
from app.infrastructure.mail.provider import mail_transport
from app.infrastructure.observability.task_context import get_task_context
from app.injection import inject
from app.modules.notification.common.interface import MAIL_TASK_NAME, MailJob, MailKind
from app.modules.notification.mail.interface import MailDispatchModule
from app.workers.app import celery_app

logger = get_logger("app.workers.mail")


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


def _archive_or_retry(
    task: Task,
    *,
    message: dict[str, object],
    delivery_attempt: int,
    reason: str,
    dispatch: MailDispatchModule,
) -> None:
    task_id, trace_id = get_task_context()
    try:
        dispatch.archive(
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
    dispatch: MailDispatchModule,
) -> None:
    if failure_reason is not None:
        _archive_or_retry(
            self,
            dispatch=dispatch,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=failure_reason,
        )
        return
    if not dispatch.enabled():
        logger.info("Email job skipped because email integration is disabled.")
        return
    try:
        job = MailPayload.model_validate(message)
    except ValidationError:
        _archive_or_retry(
            self,
            dispatch=dispatch,
            message=message,
            delivery_attempt=delivery_attempt,
            reason="invalid_payload",
        )
        return
    try:
        failure = asyncio.run(
            dispatch.send(
                MailJob(
                    kind=job.kind,
                    to_email=job.to_email,
                    user_name=job.user_name,
                    language=job.language,
                    link=job.link,
                    code=job.code,
                ),
                job.expires_at,
            )
        )
    except Exception as error:
        delay = dispatch.retry_after(delivery_attempt)
        if delay is not None:
            logger.warning("Mail delivery retry scheduled (attempt=%s).", delivery_attempt + 1)
            raise self.retry(
                kwargs={"message": message, "delivery_attempt": delivery_attempt + 1},
                countdown=delay,
                kwargsrepr="<redacted>",
            ) from None
        _archive_or_retry(
            self,
            dispatch=dispatch,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=type(error).__name__,
        )
        return
    if failure:
        _archive_or_retry(
            self,
            dispatch=dispatch,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=failure,
        )


@worker_init.connect
def initialize_mail_worker(**kwargs: object) -> None:
    """Validate SMTP once before worker pool creation, not inside each task."""
    try:
        asyncio.run(mail_transport.initialize())
    except Exception as error:
        raise SystemExit("Celery mail worker SMTP initialization failed.") from error
