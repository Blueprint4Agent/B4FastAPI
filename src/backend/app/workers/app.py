"""Worker/Beat entry point: celery -A app.workers.app:celery_app."""

from app.infrastructure.celery.provider import celery_app as celery_app
