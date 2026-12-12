import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from app.common.database import dispose_db, init_db
from app.common.redis import redis_manager
from app.core.config.settings import SETTINGS
from app.core.mail.service import MAIL_SERVICE
from app.core.object_storage import object_storage_lifespan
from app.core.observability.integration_health import INTEGRATION_HEALTH
from app.core.observability.logging import get_logger
from app.core.observability.startup_checks import STARTUP_CHECKS, record_startup_check
from app.core.observability.startup_display import (
    ShutdownDisplay,
    StartupDisplay,
    show_shutdown_farewell,
    shutdown_step,
    startup_phase,
    startup_step,
)
from app.infrastructure.database.migrations import run_startup_schema_migrations
from app.services.admin import DEMO_SNAPSHOTS
from app.services.billing import BillingService
from app.services.bootstrap import BootstrapService

logger = get_logger("app.main")


@asynccontextmanager
async def application_lifespan(app: FastAPI) -> AsyncIterator[None]:
    await DEMO_SNAPSHOTS.reset()
    await INTEGRATION_HEALTH.reset()
    STARTUP_CHECKS.clear()
    try:
        SETTINGS.validate_runtime_mode()
        with startup_step("redis"):
            await asyncio.wait_for(redis_manager.verify_startup(), timeout=5)
        with startup_step("oauth", success="Configured"):
            if not SETTINGS.OAUTH_ENABLED:
                logger.info("OAuth integration is disabled.")
            else:
                logger.info(
                    "OAuth integration enabled (providers=%s).",
                    ",".join(SETTINGS.oauth_provider_list),
                )

            oauth_errors = SETTINGS.get_oauth_validation_errors()
            if oauth_errors:
                raise RuntimeError("Invalid OAuth configuration: " + " ".join(oauth_errors))
            if SETTINGS.OAUTH_ENABLED:
                logger.info("OAuth configuration validation succeeded.")

            record_startup_check("oauth", "configured" if SETTINGS.OAUTH_ENABLED else "disabled")
        with startup_step(
            "email",
            success="Verified" if SETTINGS.SMTP_VALIDATE_ON_STARTUP else "Configured",
            detail="" if SETTINGS.SMTP_VALIDATE_ON_STARTUP else "Connection check skipped",
        ):
            await MAIL_SERVICE.initialize()
        record_startup_check(
            "email",
            "disabled"
            if not SETTINGS.EMAIL_ENABLED
            else "ok"
            if SETTINGS.SMTP_VALIDATE_ON_STARTUP
            else "configured",
        )
        with startup_step("billing"):
            await BillingService().initialize()
        record_startup_check("billing", "ok" if SETTINGS.STRIPE_ENABLED else "disabled")
        with startup_step("database", success="Ready"):
            startup_phase("database", "Migrating…")
            await run_startup_schema_migrations(SETTINGS.DATABASE_URL)
            logger.info("Database schema migration check complete (target=head).")
            startup_phase("database", "Initializing…")
            await init_db()
            logger.info("Database initialization complete.")
            app.state.bootstrap_user = None
            if not SETTINGS.LOGIN_ENABLED:
                app.state.bootstrap_user = await BootstrapService().initialize()
        logger.info("Application startup sequence complete.")
        yield
    finally:
        await DEMO_SNAPSHOTS.reset()
        await INTEGRATION_HEALTH.reset()
        try:
            with shutdown_step("database"):
                await dispose_db()
        finally:
            with shutdown_step("redis"):
                await redis_manager.close()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # The storage client is also closed if subsequent application startup fails.
    async with AsyncExitStack() as stack:
        with StartupDisplay(SETTINGS).activate():
            await stack.enter_async_context(object_storage_lifespan(app, SETTINGS))
            await stack.enter_async_context(application_lifespan(app))
        try:
            yield
        finally:
            with ShutdownDisplay(SETTINGS, redis_open=redis_manager.is_open).activate():
                await stack.aclose()
    show_shutdown_farewell(SETTINGS)
