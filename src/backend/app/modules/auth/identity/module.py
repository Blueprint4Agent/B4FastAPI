from datetime import UTC

from app.common.domain.directory import LoginRecord, LoginSummary
from app.common.domain.email import Email

from .interface import IdentityModule
from .repository import IdentityRepository


class IdentityModuleImpl(IdentityModule):
    def __init__(self, repository: IdentityRepository):
        self._repository = repository

    async def login_summary(self, user_ids: tuple[int, ...]) -> dict[int, LoginSummary]:
        result: dict[int, LoginSummary] = {
            uid: LoginSummary(login_providers=[], last_login_at=None) for uid in user_ids
        }
        for row in await self._repository.login_rows(user_ids):
            item = result[row["user_id"]]
            item["login_providers"].append(row["provider"])
            at = row["last_login_at"]
            if at is not None:
                if at.tzinfo is None:
                    at = at.replace(tzinfo=UTC)
                if item["last_login_at"] is None or at > item["last_login_at"]:
                    item["last_login_at"] = at
        for item in result.values():
            item["login_providers"].sort()
        return result

    async def bootstrap_owner(self, email: str) -> int | None:
        return await self._repository.resolve("bootstrap", email)

    async def register_bootstrap(self, user_id: int, email: str) -> None:
        await self._repository.register_bootstrap(user_id, email)

    async def demo_logins(self) -> list[LoginRecord]:
        return await self._repository.demo_logins()

    async def register_email(self, user_id: int, email: Email) -> None:
        await self._repository.register_email(user_id, Email.parse(email))

    async def resolve_email(self, email: Email) -> int | None:
        return await self._repository.resolve_email(Email.parse(email))

    async def record_login(
        self, user_id: int, email: str, ip: str, agent: str | None
    ) -> tuple[str, ...]:
        await self._repository.record_login(user_id, "email", email, ip, agent)
        return await self.connected_providers(user_id)

    async def connected_providers(self, user_id: int) -> tuple[str, ...]:
        providers = await self._repository.providers(user_id)
        return tuple(
            sorted({p.strip().lower() for p in providers if p and p.strip().lower() != "email"})
        )

    async def resolve_oauth(self, provider: str, identifier: str) -> int | None:
        return await self._repository.resolve(provider, identifier)

    async def record_oauth_login(
        self, user_id: int, provider: str, identifier: str, ip: str, agent: str | None
    ) -> None:
        recorded = await self._repository.record_login(user_id, provider, identifier, ip, agent)
        if not recorded:
            await self._repository.link(user_id, provider, identifier, ip, agent)

    async def is_bootstrap(self, user_id: int) -> bool:
        return await self._repository.has_provider(user_id, "bootstrap")
