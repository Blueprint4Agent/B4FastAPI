from asyncio import to_thread

import bcrypt
from passlib.context import CryptContext
from passlib.exc import UnknownHashError

from ..domain.password import PasswordHasher


class StoredPasswordHasher(PasswordHasher):
    _context = CryptContext(schemes=["argon2"])

    async def hash(self, password: str) -> str:
        return await to_thread(self._context.hash, password)

    async def verify(self, password: str, digest: str) -> bool:
        try:
            # Passlib's bcrypt backend probe fails with bcrypt 5. Check existing
            # bcrypt records directly, and use Argon2 for all new credentials.
            if digest.startswith(("$2a$", "$2b$", "$2y$")):
                return await to_thread(bcrypt.checkpw, password.encode(), digest.encode("ascii"))
            return await to_thread(self._context.verify, password, digest)
        except (UnknownHashError, ValueError):
            return False
