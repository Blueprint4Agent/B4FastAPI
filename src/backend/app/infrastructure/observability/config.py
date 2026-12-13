import os

from pydantic import BaseModel, ConfigDict, Field


class TelemetryConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    METRICS_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("METRICS_ENABLED", "true").lower() == "true"
    )
    TRACING_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("TRACING_ENABLED", "false").lower() == "true"
    )
    LOGS_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("LOGS_ENABLED", "false").lower() == "true"
    )
    OTEL_SERVICE_NAME: str = Field(
        default_factory=lambda: os.getenv("OTEL_SERVICE_NAME", "blueprint4fastapi-backend")
    )
    OTEL_EXPORTER_OTLP_ENDPOINT: str = Field(
        default_factory=lambda: os.getenv(
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            "http://localhost:4317",
        )
    )
    OTEL_EXPORTER_OTLP_INSECURE: bool = Field(
        default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "true").lower() == "true"
    )
    OTEL_EXPORTER_OTLP_TIMEOUT_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("OTEL_EXPORTER_OTLP_TIMEOUT_SECONDS", "10"))
    )
    OTEL_TRACE_SAMPLE_RATIO: float = Field(
        default_factory=lambda: float(os.getenv("OTEL_TRACE_SAMPLE_RATIO", "1.0"))
    )
