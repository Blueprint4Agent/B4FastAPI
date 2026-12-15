import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette._utils import get_route_path

from app.common.logging import get_logger
from app.config.runtime import (
    application_config,
    database_config,
    mail_config,
    oauth_config,
    session_config,
    storage_config,
)
from app.infrastructure.database.migrations import run_startup_schema_migrations
from app.infrastructure.database.provider import dispose_db, init_db
from app.infrastructure.mail.provider import mail_transport
from app.infrastructure.object_storage.provider import object_storage_lifespan, request_storage
from app.infrastructure.observability.display import display_options
from app.infrastructure.observability.integration_health import INTEGRATION_HEALTH
from app.infrastructure.observability.log_export import setup_log_export
from app.infrastructure.observability.logging import configure_request_context_logging
from app.infrastructure.observability.metrics import setup_metrics
from app.infrastructure.observability.request_context import (
    add_request_context_headers,
    reset_request_context,
    resolve_request_id,
    resolve_trace_id,
    set_request_context,
)
from app.infrastructure.observability.startup_checks import STARTUP_CHECKS, record_startup_check
from app.infrastructure.observability.startup_display import (
    ShutdownDisplay,
    StartupDisplay,
    configure_startup_console,
    show_shutdown_farewell,
    shutdown_step,
    startup_phase,
    startup_step,
)
from app.infrastructure.observability.tracing import setup_tracing
from app.infrastructure.redis.provider import redis_manager
from app.routers.account import UserResponse
from app.routers.exception_handlers import register_exception_handlers
from app.routers.frontend import PrefixPathMiddleware, RuntimeStaticFiles, validate_frontend_path
from app.routers.openapi import register_openapi_contracts, swagger_schema
from app.routers.v1 import (
    account_recovery,
    admin,
    billing_account,
    billing_catalog,
    billing_invoices,
    billing_portal,
    billing_subscription,
    billing_webhook,
    developer_access,
    events,
    inbox,
    inquiry,
    my_account,
    oauth,
    registration,
    session,
    sign_in,
    user_directory,
)
from app.usecases.admin.demo_access import reset_demo_cache
from app.usecases.health import get_readiness
from app.usecases.startup.bootstrap import initialize
from app.usecases.startup.client_profile import client_config
from app.usecases.startup.initialize_billing import initialize_billing


class HealthCheckResult(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, str]


logger = get_logger("app.main")

ACCOUNT_ROUTERS = (
    registration.router,
    sign_in.router,
    oauth.router,
    session.router,
    my_account.router,
    user_directory.router,
    account_recovery.router,
)


class AppConfigResponse(BaseModel):
    api_base_path: str
    app_mode: Literal["development", "production"]
    app_layout: Literal["sidebar", "topnav", "focused"] = "sidebar"
    demo_enabled: bool = False
    login_enabled: bool
    frontend_base_path: str
    email_enabled: bool
    oauth_enabled: bool
    billing_enabled: bool
    oauth_providers: list[str]
    bootstrap_user: UserResponse | None = None
    bootstrap_access_token: str | None = None


@asynccontextmanager
async def application_lifespan(app: FastAPI) -> AsyncIterator[None]:
    await reset_demo_cache()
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
            billing_enabled = await initialize_billing()
        record_startup_check("billing", "ok" if billing_enabled else "disabled")
        with startup_step("database", success="Ready"):
            startup_phase("database", "Migrating…")
            await run_startup_schema_migrations(database_config.DATABASE_URL)
            logger.info("Database schema migration check complete (target=head).")
            startup_phase("database", "Initializing…")
            await init_db()
            logger.info("Database initialization complete.")
            app.state.bootstrap_user = None
            if not application_config.LOGIN_ENABLED:
                app.state.bootstrap_user = UserResponse.model_validate(await initialize())
        logger.info("Application startup sequence complete.")
        yield
    finally:
        await reset_demo_cache()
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


def create_app() -> FastAPI:
    static_dist_dir = (Path(__file__).resolve().parent / "static" / "dist").resolve()
    log_level_name = application_config.LOG_LEVEL.upper()
    log_level_value = logging.getLevelName(log_level_name)
    if not isinstance(log_level_value, int):
        log_level_name = "INFO"
        log_level_value = logging.INFO

    logging.getLogger("uvicorn.error").setLevel(log_level_value)
    logging.getLogger("uvicorn.access").setLevel(log_level_value)
    logging.getLogger("uvicorn").setLevel(log_level_value)
    configure_request_context_logging()
    configure_startup_console(display_options())
    setup_log_export()

    validate_frontend_path(static_dist_dir, application_config.APP_BASE_PATH)
    app = FastAPI(
        root_path=application_config.APP_BASE_PATH,
        title=application_config.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
        swagger_ui_parameters={"url": "./docs/openapi.json"},
        docs_url="/docs" if application_config.SWAGGER_ENABLED else None,
        redoc_url="/redoc" if application_config.SWAGGER_ENABLED else None,
        openapi_url="/openapi.json" if application_config.SWAGGER_ENABLED else None,
    )

    logger.info("App log level set to %s.", log_level_name)

    app.state.bootstrap_user = None
    app.add_middleware(PrefixPathMiddleware, base_path=application_config.APP_BASE_PATH)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=application_config.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Trace-ID"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        request_id = resolve_request_id(request)
        trace_id = resolve_trace_id(request)
        storage_token = request_storage.set(getattr(request.app.state, "object_storage", None))
        tokens = set_request_context(request_id=request_id, trace_id=trace_id)
        try:
            response = await call_next(request)
            add_request_context_headers(
                response,
                request_id=request_id,
                trace_id=trace_id,
            )
            return response
        finally:
            request_storage.reset(storage_token)
            reset_request_context(tokens)

    register_exception_handlers(app)

    @app.get("/ping")
    async def ping():
        return {"status": "ok", "message": "pong"}

    @app.get("/health/live", response_model=HealthCheckResult)
    async def health_live():
        return HealthCheckResult(status="ok")

    @app.get(
        "/health/ready",
        response_model=ReadinessResponse,
        responses={
            status.HTTP_503_SERVICE_UNAVAILABLE: {
                "model": ReadinessResponse,
                "description": "One or more required dependencies are unavailable",
            },
        },
    )
    async def health_ready():
        readiness = await get_readiness()
        if readiness.status != "ok":
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=ReadinessResponse.model_validate(
                    readiness, from_attributes=True
                ).model_dump(),
            )
        return readiness

    @app.get("/config", response_model=AppConfigResponse)
    async def config(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return await client_config(
            app.state.bootstrap_user.id if app.state.bootstrap_user else None
        )

    if app.docs_url:

        @app.get("/docs/openapi.json", include_in_schema=False)
        async def swagger_openapi():
            return swagger_schema(app)

    setup_metrics(app)
    setup_tracing(app)

    app.include_router(inbox.router, prefix="/api/v1/inbox", tags=["Inbox"])
    app.include_router(inquiry.router, prefix="/api/v1/inquiries", tags=["Inquiries"])
    app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])
    for router in ACCOUNT_ROUTERS:
        app.include_router(router, prefix="/api/v1/auth", tags=["Auth"])
    app.include_router(developer_access.router, prefix="/api/v1/api-keys", tags=["API Keys"])
    app.include_router(billing_webhook.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(billing_account.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(billing_subscription.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(billing_catalog.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(billing_invoices.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(billing_portal.router, prefix="/api/v1/billing", tags=["Billing"])
    app.include_router(events.router, prefix="/api/v1/events", tags=["Events"])

    if static_dist_dir.exists():
        frontend = RuntimeStaticFiles(
            static_dist_dir, application_config.APP_BASE_PATH, application_config.APP_BASE_URL
        )
        app.mount("/", frontend, name="frontend")

        @app.exception_handler(404)
        async def spa_fallback(request: Request, exc):
            accepts_html = "text/html" in request.headers.get("accept", "")
            route_path = get_route_path(request.scope)
            is_api_path = route_path.startswith("/api/")
            # Missing public documents/assets must remain 404 (including deleted
            # discovery URLs); never disguise them as the application shell.
            is_document_path = (
                route_path == "/about"
                or route_path.startswith("/about/")
                or bool(Path(route_path).suffix)
            )
            if (
                request.method in {"GET", "HEAD"}
                and accepts_html
                and not is_api_path
                and not is_document_path
            ):
                index_path = static_dist_dir / "index.html"
                if index_path.exists():
                    return await frontend.document_response(index_path, request.scope)

            # Preserve API error payload shape for domain 404 responses.
            if is_api_path:
                detail = getattr(exc, "detail", "Not Found")
                return JSONResponse(
                    status_code=status.HTTP_404_NOT_FOUND, content={"detail": detail}
                )

            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not Found"}
            )

    register_openapi_contracts(app)
    return app


app = create_app()
