from typing import Protocol

from .domain.entity import CustomerIdentity


class CustomerRepository(Protocol):
    async def get(self, user_id: int, livemode: bool) -> CustomerIdentity | None: ...

    async def reserve(self, user_id: int, livemode: bool) -> CustomerIdentity: ...

    async def bind(self, user_id: int, livemode: bool, customer_id: str) -> str: ...
