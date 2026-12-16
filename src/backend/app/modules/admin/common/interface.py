from datetime import datetime
from typing import TypedDict


class AdminStatus(TypedDict):
    status: str
    checked_at: datetime
    connections: list[dict[str, object]]
    startup_checks: dict[str, dict[str, object]]
    integration_checks: dict[str, dict[str, object]]
    environment_values: dict[str, str | bool]
    environment: dict[str, str | bool | list[str]]
