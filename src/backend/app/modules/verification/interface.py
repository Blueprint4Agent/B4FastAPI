from typing import Protocol


class VerificationModule(Protocol):
    """Issue email tokens and consume password change proofs."""

    async def issue(self, user_id: int) -> str: ...
    async def consume_password_code(self, user_id: int, code: str) -> None: ...
