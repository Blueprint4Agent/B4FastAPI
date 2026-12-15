import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from urllib.parse import urlsplit

from fastapi import FastAPI

from app.config.runtime import storage_config
from app.core.observability.logging import get_logger
from app.core.observability.startup_display import shutdown_step, startup_step
from app.infrastructure.object_storage.base import ActiveStorage, ObjectStorage, StorageError
from app.infrastructure.object_storage.client import create_object_storage
from app.infrastructure.object_storage.config import StorageConfig

logger = get_logger(__name__)


def storage_identity() -> str:
    """Nonsecret fingerprint prevents reading/deleting a key in a different location."""
    source = [storage_config.OBJECT_STORAGE_PROVIDER]
    if storage_config.OBJECT_STORAGE_PROVIDER == "local":
        source.append(str(storage_config.OBJECT_STORAGE_LOCAL_ROOT.resolve()))
    else:
        source.extend(
            [
                storage_config.OBJECT_STORAGE_S3_ENDPOINT_URL.rstrip("/"),
                storage_config.OBJECT_STORAGE_S3_BUCKET,
                storage_config.OBJECT_STORAGE_S3_REGION
                if storage_config.OBJECT_STORAGE_PROVIDER != "r2"
                else "auto",
            ]
        )
    return hashlib.sha256(json.dumps(source).encode()).hexdigest()


def storage_connection() -> tuple[str, str | None, int | None]:
    transport, storage_port = "filesystem", None
    if storage_config.OBJECT_STORAGE_PROVIDER != "local":
        transport = "https"
        storage_port = 443
        endpoint = storage_config.OBJECT_STORAGE_S3_ENDPOINT_URL
        if endpoint:
            try:
                parsed = urlsplit(endpoint)
                transport = parsed.scheme if parsed.scheme in {"https", "http"} else None
                storage_port = (
                    (parsed.port or (443 if transport == "https" else 80)) if transport else None
                )
            except ValueError:
                transport, storage_port = None, None
    return storage_config.OBJECT_STORAGE_PROVIDER, transport, storage_port


# Each ASGI app owns its storage client. Concurrent apps must not share a global client.
request_storage: ContextVar[ObjectStorage | None] = ContextVar("request_storage", default=None)


@asynccontextmanager
async def object_storage_lifespan(app: FastAPI, settings: StorageConfig) -> AsyncIterator[None]:
    storage: ObjectStorage | None = None
    provider = settings.OBJECT_STORAGE_PROVIDER
    try:
        logger.info("Object storage startup check started (provider=%s).", provider)
        try:
            with startup_step("storage"):
                storage = await create_object_storage(settings)
                await storage.check_connection()
        except (StorageError, ValueError) as exc:
            code = exc.code.value if isinstance(exc, StorageError) else "invalid_configuration"
            logger.error(
                "Object storage startup check failed (provider=%s, code=%s).", provider, code
            )
            raise
        logger.info("Object storage startup check succeeded (provider=%s).", provider)
        app.state.object_storage = storage
        yield
    finally:
        if storage is not None:
            try:
                with shutdown_step("storage"):
                    await storage.close()
            finally:
                if getattr(app.state, "object_storage", None) is storage:
                    del app.state.object_storage


def provide_active_storage() -> ActiveStorage:
    storage = request_storage.get()
    if storage is None:
        raise RuntimeError("Object storage is unavailable outside the application lifespan")
    return ActiveStorage(storage, storage_identity())
