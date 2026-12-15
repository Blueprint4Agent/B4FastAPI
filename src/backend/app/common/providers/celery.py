from functools import cache

from app.config.runtime import celery_config
from app.core.celery.context import ContextTask
from app.core.observability.request_context import get_trace_id
from app.infrastructure.celery.client import CeleryPublisher, create_client
from app.infrastructure.celery.config import CeleryConfig
from app.infrastructure.celery.interface import TaskPublisher


def create_celery_app(settings: CeleryConfig):
    return create_client(
        settings,
        task_cls=ContextTask,
        include=[
            "app.core.celery.tasks",
            "app.core.celery.mail",
            "app.core.celery.notifications",
            "app.core.celery.billing",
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
