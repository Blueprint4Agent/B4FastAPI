"""Refresh stale DB subscription snapshots without browser polling."""

import asyncio

from app.common.logging import get_logger
from app.infrastructure.database.provider import dispose_db
from app.workers.app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="b4fastapi.billing.reconcile")
def reconcile_billing() -> None:
    from app.usecases.billing_subscription.reconcile_subscriptions import reconcile_subscriptions

    async def run():
        try:
            for user_id in await reconcile_subscriptions():
                logger.warning("Subscription reconciliation failed (user_id=%s).", user_id)
        finally:
            await dispose_db()

    asyncio.run(run())
