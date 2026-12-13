import asyncio
from collections.abc import Callable
from uuid import uuid4

from celery import Celery, Task

from .config import CeleryConfig
from .interface import TaskPublisher


def create_client(
    settings: CeleryConfig, *, task_cls: type[Task], include: list[str], beat_schedule: dict
) -> Celery:
    app = Celery("b4fastapi", broker=settings.celery_broker_url, task_cls=task_cls, include=include)
    app.conf.update(
        accept_content=["json"],
        task_serializer="json",
        result_serializer="json",
        task_ignore_result=True,
        result_backend=None,
        enable_utc=True,
        timezone="UTC",
        task_default_queue=settings.CELERY_QUEUE,
        broker_transport_options={
            "global_keyprefix": settings.CELERY_KEY_PREFIX,
            "visibility_timeout": 3600,
            "socket_connect_timeout": 5,
            "socket_timeout": 5,
        },
        visibility_timeout=3600,
        broker_connection_timeout=5,
        broker_connection_retry_on_startup=True,
        task_publish_retry_policy={"max_retries": 2, "interval_start": 0, "interval_step": 0.2},
        worker_prefetch_multiplier=1,
        task_acks_late=True,
        # Worker loss redelivers unacked tasks; domain handlers must be idempotent.
        task_reject_on_worker_lost=True,
        task_soft_time_limit=240,
        task_time_limit=300,
        worker_hijack_root_logger=False,
        worker_redirect_stdouts=False,
        beat_schedule=beat_schedule,
    )
    return app


class CeleryPublisher(TaskPublisher):
    def __init__(self, client: Celery, trace_id: Callable[[], str | None]):
        self._client = client
        self._trace_id = trace_id

    async def publish(self, name: str, *, payload: dict[str, object]) -> str:
        task_id = str(uuid4())
        trace_id = self._trace_id()
        await asyncio.to_thread(
            self._client.send_task,
            name,
            kwargs=payload,
            task_id=task_id,
            headers={"trace_id": trace_id},
            argsrepr="()",
            kwargsrepr="<redacted>",
        )
        return task_id
