import logging

from celery import Task
from celery.signals import after_setup_logger

from app.infrastructure.observability.logging import (
    RequestContextFilter,
    configure_request_context_logging,
)
from app.infrastructure.observability.task_context import task_log_context


class ContextTask(Task):
    """Bind correlation IDs only for the lifetime of this task execution."""

    abstract = True

    def __call__(self, *args: object, **kwargs: object) -> object:
        headers = self.request.headers or {}
        with task_log_context(
            task_id=self.request.id or "", trace_id=str(headers.get("trace_id") or "")
        ):
            return super().__call__(*args, **kwargs)


@after_setup_logger.connect
def configure_worker_logging(logger: logging.Logger, **kwargs: object) -> None:
    configure_request_context_logging()
    for handler in logger.handlers:
        handler.addFilter(RequestContextFilter())
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s%(request_context)s %(message)s")
        )
