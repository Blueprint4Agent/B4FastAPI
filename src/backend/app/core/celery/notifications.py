"""Outbox drain task; Beat recovers broker outages and expired worker leases."""

import asyncio

from app.common.providers.database import dispose_db
from app.core.celery.app import celery_app


@celery_app.task(name="b4fastapi.notifications.drain")
def drain_notifications() -> None:
    from app.usecases.notifications import deliver_notifications

    async def run():
        try:
            await deliver_notifications()
        finally:
            await dispose_db()

    asyncio.run(run())
