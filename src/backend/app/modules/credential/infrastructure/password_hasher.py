from app.utils.security import hash_password, verify_password

from ..domain.password import PasswordHasher


class StoredPasswordHasher(PasswordHasher):
    def hash(self, password: str) -> str:
        return hash_password(password)

    def verify(self, password: str, digest: str) -> bool:
        return verify_password(password, digest)
