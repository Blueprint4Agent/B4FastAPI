from typing import Protocol


class ProfilePhotoModule(Protocol):
    async def cleanup(self, reference: dict | None) -> None: ...
