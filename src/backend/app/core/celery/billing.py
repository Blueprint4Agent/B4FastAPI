"""Refresh stale DB subscription snapshots without browser polling."""

import asyncio

from app.common.providers.database import dispose_db
from app.core.celery.app import celery_app
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="b4fastapi.billing.reconcile")
def reconcile_billing() -> None:
    from app.usecases.billing_subscription import reconcile_subscriptions

    async def run():
        try:
            for user_id in await reconcile_subscriptions():
                logger.warning("Subscription reconciliation failed (user_id=%s).", user_id)
        finally:
            await dispose_db()

    asyncio.run(run())
