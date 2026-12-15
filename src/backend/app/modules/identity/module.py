from .interface import IdentityModule
from .repository import IdentityRepository


class IdentityModuleImpl(IdentityModule):
    def __init__(self, repository: IdentityRepository):
        self._repository = repository

    async def demo_logins(self) -> list[dict]:
        return await self._repository.demo_logins()

    async def register_email(self, user_id: int, email: str) -> None:
        await self._repository.register_email(user_id, email)

    async def resolve_email(self, email: str) -> int | None:
        return await self._repository.resolve("email", email)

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
