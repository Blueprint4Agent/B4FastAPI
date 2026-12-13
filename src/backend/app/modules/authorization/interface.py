from typing import Protocol


class AuthorizationModule(Protocol):
    def authorize(self, role: str, permission: str) -> None: ...
