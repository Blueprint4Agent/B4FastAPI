import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class StorageConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    OBJECT_STORAGE_PROVIDER: Literal["local", "s3", "r2", "supabase"] = Field(
        default_factory=lambda: os.getenv("OBJECT_STORAGE_PROVIDER", "local"), validate_default=True
    )
    OBJECT_STORAGE_LOCAL_ROOT: Path = Field(
        default_factory=lambda: Path(
            os.getenv("OBJECT_STORAGE_LOCAL_ROOT")
            or str(Path(__file__).resolve().parents[3] / "data/object-storage")
        )
    )
    OBJECT_STORAGE_MAX_BYTES: int = Field(
        default_factory=lambda: int(os.getenv("OBJECT_STORAGE_MAX_BYTES", "8388608")),
        ge=1,
        le=104857600,
        validate_default=True,
    )
    OBJECT_STORAGE_TIMEOUT_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("OBJECT_STORAGE_TIMEOUT_SECONDS", "10")),
        ge=1,
        le=120,
        validate_default=True,
    )
    OBJECT_STORAGE_S3_ENDPOINT_URL: str = Field(
        default_factory=lambda: os.getenv("OBJECT_STORAGE_S3_ENDPOINT_URL", "")
    )
    OBJECT_STORAGE_S3_BUCKET: str = Field(
        default_factory=lambda: os.getenv("OBJECT_STORAGE_S3_BUCKET", "")
    )
    OBJECT_STORAGE_S3_REGION: str = Field(
        default_factory=lambda: os.getenv("OBJECT_STORAGE_S3_REGION", "")
    )
    OBJECT_STORAGE_S3_ACCESS_KEY_ID: SecretStr = Field(
        default_factory=lambda: SecretStr(os.getenv("OBJECT_STORAGE_S3_ACCESS_KEY_ID", "")),
        repr=False,
        exclude=True,
    )
    OBJECT_STORAGE_S3_SECRET_ACCESS_KEY: SecretStr = Field(
        default_factory=lambda: SecretStr(os.getenv("OBJECT_STORAGE_S3_SECRET_ACCESS_KEY", "")),
        repr=False,
        exclude=True,
    )
    OBJECT_STORAGE_S3_SESSION_TOKEN: SecretStr = Field(
        default_factory=lambda: SecretStr(os.getenv("OBJECT_STORAGE_S3_SESSION_TOKEN", "")),
        repr=False,
        exclude=True,
    )
    OBJECT_STORAGE_S3_ADDRESSING_STYLE: Literal["auto", "path", "virtual"] = Field(
        default_factory=lambda: os.getenv("OBJECT_STORAGE_S3_ADDRESSING_STYLE", "auto"),
        validate_default=True,
    )

    APP_MODE: Literal["development", "production"]

    def model_post_init(self, context: object) -> None:
        self.validate_object_storage()

    def validate_object_storage(self) -> None:
        if self.OBJECT_STORAGE_PROVIDER == "local":
            if not self.OBJECT_STORAGE_LOCAL_ROOT.is_absolute():
                raise ValueError("OBJECT_STORAGE_LOCAL_ROOT must be an absolute path.")
            return
        if not self.OBJECT_STORAGE_S3_BUCKET.strip() or "/" in self.OBJECT_STORAGE_S3_BUCKET:
            raise ValueError("OBJECT_STORAGE_S3_BUCKET must be a bucket name.")
        endpoint = self.OBJECT_STORAGE_S3_ENDPOINT_URL
        if endpoint:
            parsed = urlsplit(endpoint)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "OBJECT_STORAGE_S3_ENDPOINT_URL must be an HTTP(S) endpoint without credentials/query/fragment."
                )
            if self.OBJECT_STORAGE_PROVIDER == "r2" and parsed.path not in {"", "/"}:
                raise ValueError(
                    "R2 endpoint must contain only the account host, without a bucket/path; "
                    "set the bucket separately in OBJECT_STORAGE_S3_BUCKET."
                )
            if self.APP_MODE == "production" and parsed.scheme != "https":
                raise ValueError("Production object storage requires HTTPS.")
        if self.OBJECT_STORAGE_PROVIDER != "r2" and not self.OBJECT_STORAGE_S3_REGION.strip():
            raise ValueError("OBJECT_STORAGE_S3_REGION is required for s3/supabase.")
        has_key = bool(self.OBJECT_STORAGE_S3_ACCESS_KEY_ID.get_secret_value())
        has_secret = bool(self.OBJECT_STORAGE_S3_SECRET_ACCESS_KEY.get_secret_value())
        if has_key != has_secret:
            raise ValueError("Object storage access key and secret key must be set together.")
        if self.OBJECT_STORAGE_S3_SESSION_TOKEN.get_secret_value() and not has_key:
            raise ValueError(
                "Object storage session token requires explicit access and secret keys."
            )
        if self.OBJECT_STORAGE_PROVIDER in {"r2", "supabase"} and (not endpoint or not has_key):
            raise ValueError(
                "r2/supabase require OBJECT_STORAGE_S3_ENDPOINT_URL and S3 access/secret keys."
            )
