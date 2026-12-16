"""Outbox drain task; Beat recovers broker outages and expired worker leases."""

import asyncio

from app.infrastructure.database.provider import dispose_db
from app.workers.app import celery_app


@celery_app.task(name="b4fastapi.notifications.drain")
def drain_notifications() -> None:
    from app.usecases.notifications.deliver_notifications import deliver_notifications

    async def run():
        try:
            await deliver_notifications()
        finally:
            await dispose_db()

    asyncio.run(run())
