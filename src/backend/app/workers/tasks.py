"""Explicit diagnostic task; no periodic or billing work is scheduled by default."""

from app.common.logging import get_logger
from app.workers.app import celery_app

logger = get_logger("app.workers.tasks")


@celery_app.task(name="b4fastapi.probe")
def probe() -> str:
    """Confirm broker-to-worker delivery without touching application data."""
    logger.info("Celery probe completed.")
    return "ok"
