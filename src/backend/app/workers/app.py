"""Worker/Beat entry point: celery -A app.workers.app:celery_app."""

from app.common.providers.celery import celery_app as celery_app
