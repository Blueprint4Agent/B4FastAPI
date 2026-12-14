from botocore.exceptions import BotoCoreError
from starlette.concurrency import run_in_threadpool

from app.infrastructure.object_storage.base import (
    ObjectStorage,
    StorageError,
    StorageErrorCode,
)
from app.infrastructure.object_storage.config import StorageConfig
from app.infrastructure.object_storage.local import LocalObjectStorage
from app.infrastructure.object_storage.s3 import S3ObjectStorage, create_s3_client


async def create_object_storage(settings: StorageConfig) -> ObjectStorage:
    settings.validate_object_storage()
    if settings.OBJECT_STORAGE_PROVIDER == "local":
        storage = LocalObjectStorage(
            settings.OBJECT_STORAGE_LOCAL_ROOT, settings.OBJECT_STORAGE_MAX_BYTES
        )
        await storage.initialize()
        return storage
    try:
        client = await run_in_threadpool(create_s3_client, settings)
    except (BotoCoreError, OSError):
        raise StorageError(StorageErrorCode.UNAVAILABLE) from None
    return S3ObjectStorage(
        client, settings.OBJECT_STORAGE_S3_BUCKET, settings.OBJECT_STORAGE_MAX_BYTES
    )
