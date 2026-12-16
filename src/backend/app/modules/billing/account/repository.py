from contextlib import AbstractAsyncContextManager
from typing import Protocol

from app.modules.billing.common.domain.entity import CustomerIdentity


class AccountRepository(Protocol):
    def locked(
        self, user_id: int, livemode: bool
    ) -> AbstractAsyncContextManager[CustomerIdentity | None]: ...
