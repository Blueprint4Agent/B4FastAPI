"""Worker/Beat entry point: celery -A app.core.celery.app:celery_app."""

from app.common.providers.celery import celery_app as celery_app
