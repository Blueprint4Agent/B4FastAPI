from .domain.welcome import Welcome
from .interface import InboxModule
from .repository import InboxRepository


class InboxModuleImpl(InboxModule):
    def __init__(self, repository: InboxRepository, message: Welcome):
        self._repository = repository
        self._message = message

    async def welcome(self, user_id: int) -> None:
        await self._repository.add_welcome(
            user_id,
            self._message.title,
            self._message.body,
        )
