import hashlib
import json
from contextvars import ContextVar
from urllib.parse import urlsplit

from app.common.config.runtime import storage_config
from app.core.object_storage import ObjectStorage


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
