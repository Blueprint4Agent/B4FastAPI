from .interface import InboxModule
from .repository import InboxRepository


class InboxModuleImpl(InboxModule):
    def __init__(self, repository: InboxRepository, brand: str):
        self._repository = repository
        self._brand = brand

    async def welcome(self, user_id: int) -> None:
        await self._repository.add_welcome(
            user_id,
            f"Welcome to {self._brand}",
            f"Your account is ready. Welcome to {self._brand}.",
        )
