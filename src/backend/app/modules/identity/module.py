from .interface import IdentityModule
from .repository import IdentityRepository


class IdentityModuleImpl(IdentityModule):
    def __init__(self, repository: IdentityRepository):
        self._repository = repository

    async def register_email(self, user_id: int, email: str) -> None:
        await self._repository.register_email(user_id, email)

    async def resolve_email(self, email: str) -> int | None:
        return await self._repository.resolve_email(email)

    async def record_login(
        self, user_id: int, email: str, ip: str, agent: str | None
    ) -> tuple[str, ...]:
        providers = await self._repository.record_login(user_id, email, ip, agent)
        return tuple(
            sorted({p.strip().lower() for p in providers if p and p.strip().lower() != "email"})
        )
