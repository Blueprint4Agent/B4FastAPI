from collections.abc import Callable
from datetime import UTC, datetime

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord
from app.modules.admin.common.interface import AdminStatus
from app.modules.admin.demo.exceptions import DemoDisabled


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
