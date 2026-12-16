from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord
from app.modules.admin.exceptions import DemoDisabled
from app.modules.admin.interface import AdminStatus


def _demo_day(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


class DemoPolicy:
    @staticmethod
    def require_enabled(enabled: bool) -> None:
        if not enabled:
            raise DemoDisabled()

    @staticmethod
    def public_status(status: AdminStatus) -> AdminStatus:
        return {
            **status,
            "connections": [{**row, "host": None, "port": None} for row in status["connections"]],
        }

    @staticmethod
    def mask(
        accounts: list[AccountSummary], logins: list[LoginRecord], alias: Callable[[int], str]
    ) -> list[DirectoryUser]:
        by_user: dict[int, list[LoginRecord]] = {}
        for login in logins:
            by_user.setdefault(login["user_id"], []).append(login)
        items = []
        for row in accounts:
            token = alias(row["id"])
            linked = by_user.get(row["id"], [])
            last = max(
                (entry["last_login_at"] for entry in linked if entry["last_login_at"]), default=None
            )
            items.append(
                dict(
                    id=int(token, 16),
                    name=f"User {token}",
                    email=f"{token}@demo.invalid",
                    role=row["role"],
                    is_active=row["is_active"],
                    is_verified=row["is_verified"],
                    created_at=_demo_day(row["created_at"]),
                    last_login_at=_demo_day(last),
                    login_providers=sorted({entry["provider"] for entry in linked}),
                )
            )
        return items

    @staticmethod
    def page(
        items: list[DirectoryUser],
        page: int,
        page_size: int,
        search: str,
        role: str | None,
        is_active: bool | None,
    ) -> DirectoryPage:
        summary = dict(
            total_users=len(items),
            active_users=sum(item["is_active"] for item in items),
            admin_users=sum(item["role"] == "admin" for item in items),
            manager_users=sum(item["role"] == "manager" for item in items),
        )
        needle = search.strip().casefold()
        filtered = [
            item
            for item in items
            if (not needle or needle in item["name"].casefold() or needle in item["email"])
            and (role is None or item["role"] == role)
            and (is_active is None or item["is_active"] == is_active)
        ]
        return dict(
            items=filtered[(page - 1) * page_size : page * page_size],
            total=len(filtered),
            page=page,
            page_size=page_size,
            summary=summary,
        )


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
                STRIPE_ENABLED=self.configured,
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
