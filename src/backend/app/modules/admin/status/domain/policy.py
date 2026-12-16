from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.modules.admin.common.interface import AdminStatus


@dataclass(frozen=True, slots=True)
class StatusPolicy:
    mode: str
    login: bool
    email: bool
    oauth: bool
    configured: bool
    providers: Callable[[], list[str]]

    def report(self, observed: dict, *, enabled: bool, live: bool) -> AdminStatus:
        in_memory = observed["in_memory"]
        connections = observed["connections"]
        checks = observed["integration_checks"]
        healthy = all(c["status"] == "ok" for c in connections) and all(
            c["status"] in ("ok", "disabled") for c in checks.values()
        )
        return dict(
            status="ok" if healthy else "degraded",
            checked_at=datetime.now(UTC),
            connections=connections,
            startup_checks=observed["startup_checks"],
            integration_checks=checks,
            environment_values=dict(
                APP_MODE=self.mode,
                EMAIL_ENABLED=self.email,
                LOGIN_ENABLED=self.login,
                OAUTH_ENABLED=self.oauth,
                BILLING_ENABLED=self.configured,
                REDIS_IN_MEMORY=in_memory,
            ),
            environment=dict(
                app_mode=self.mode,
                email_enabled=self.email,
                login_enabled=self.login,
                oauth_enabled=self.login and self.oauth,
                oauth_providers=self.providers() if self.login and self.oauth else [],
                billing_configured=self.configured,
                billing_enabled=enabled,
                billing_mode=("live" if live else "test") if enabled else "disabled",
                developer_enabled=self.mode == "development",
                redis_in_memory=in_memory,
            ),
        )


class StatusReport(Protocol):
    @property
    def email(self) -> bool: ...
    def report(self, observed: dict, *, enabled: bool, live: bool) -> AdminStatus: ...
