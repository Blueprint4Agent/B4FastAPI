from functools import cache

from app.config.runtime import celery_config
from app.infrastructure.celery.client import CeleryPublisher, create_client
from app.infrastructure.celery.config import CeleryConfig
from app.infrastructure.celery.context import ContextTask
from app.infrastructure.celery.interface import TaskPublisher
from app.infrastructure.observability.request_context import get_trace_id


def create_celery_app(settings: CeleryConfig):
    return create_client(
        settings,
        task_cls=ContextTask,
        include=[
            "app.workers.tasks",
            "app.workers.mail",
            "app.workers.notifications",
            "app.workers.billing",
        ],
        beat_schedule={
            "lifecycle-mail-outbox": {"task": "b4fastapi.notifications.drain", "schedule": 60.0},
            "billing-reconciliation": {"task": "b4fastapi.billing.reconcile", "schedule": 300.0},
        },
    )


celery_app = create_celery_app(celery_config)
task_publisher: TaskPublisher = CeleryPublisher(celery_app, get_trace_id)


@cache
def provide_task_publisher() -> TaskPublisher:
    return task_publisher
