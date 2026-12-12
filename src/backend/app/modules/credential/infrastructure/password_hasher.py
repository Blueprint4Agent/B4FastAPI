from asyncio import to_thread

from app.utils.security import hash_password, verify_password

from ..domain.password import PasswordHasher


class StoredPasswordHasher(PasswordHasher):
    async def hash(self, password: str) -> str:
        return await to_thread(hash_password, password)

    async def verify(self, password: str, digest: str) -> bool:
        return await to_thread(verify_password, password, digest)
