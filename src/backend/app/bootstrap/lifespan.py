import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from app.common.providers.database import dispose_db, init_db
from app.common.providers.mail import mail_transport
from app.common.providers.redis import redis_manager
from app.common.providers.storage import object_storage_lifespan
from app.config.runtime import (
    application_config,
    billing_config,
    database_config,
    mail_config,
    oauth_config,
    session_config,
    storage_config,
)
from app.core.observability.display import display_options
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
from app.usecases import startup
from app.usecases.contracts.account import UserResponse

logger = get_logger("app.main")


@asynccontextmanager
async def application_lifespan(app: FastAPI) -> AsyncIterator[None]:
    await DEMO_SNAPSHOTS.reset()
    await INTEGRATION_HEALTH.reset()
    STARTUP_CHECKS.clear()
    try:
        application_config.validate_runtime_mode()
        session_config.validate_signing_key()
        with startup_step("redis"):
            await asyncio.wait_for(redis_manager.verify_startup(), timeout=5)
        with startup_step("oauth", success="Configured"):
            if not oauth_config.OAUTH_ENABLED:
                logger.info("OAuth integration is disabled.")
            else:
                logger.info(
                    "OAuth integration enabled (providers=%s).",
                    ",".join(oauth_config.oauth_provider_list),
                )

            oauth_errors = oauth_config.get_oauth_validation_errors()
            if oauth_errors:
                raise RuntimeError("Invalid OAuth configuration: " + " ".join(oauth_errors))
            if oauth_config.OAUTH_ENABLED:
                logger.info("OAuth configuration validation succeeded.")

            record_startup_check(
                "oauth", "configured" if oauth_config.OAUTH_ENABLED else "disabled"
            )
        with startup_step(
            "email",
            success="Verified" if mail_config.SMTP_VALIDATE_ON_STARTUP else "Configured",
            detail="" if mail_config.SMTP_VALIDATE_ON_STARTUP else "Connection check skipped",
        ):
            await mail_transport.initialize()
        record_startup_check(
            "email",
            "disabled"
            if not mail_config.EMAIL_ENABLED
            else "ok"
            if mail_config.SMTP_VALIDATE_ON_STARTUP
            else "configured",
        )
        with startup_step("billing"):
            await BillingService().initialize()
        record_startup_check("billing", "ok" if billing_config.STRIPE_ENABLED else "disabled")
        with startup_step("database", success="Ready"):
            startup_phase("database", "Migrating…")
            await run_startup_schema_migrations(database_config.DATABASE_URL)
            logger.info("Database schema migration check complete (target=head).")
            startup_phase("database", "Initializing…")
            await init_db()
            logger.info("Database initialization complete.")
            app.state.bootstrap_user = None
            if not application_config.LOGIN_ENABLED:
                app.state.bootstrap_user = UserResponse.model_validate(await startup.initialize())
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
        with StartupDisplay(display_options()).activate():
            await stack.enter_async_context(object_storage_lifespan(app, storage_config))
            await stack.enter_async_context(application_lifespan(app))
        try:
            yield
        finally:
            with ShutdownDisplay(display_options(), redis_open=redis_manager.is_open).activate():
                await stack.aclose()
    show_shutdown_farewell(display_options())
