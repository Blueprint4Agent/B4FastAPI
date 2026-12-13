import secrets

from ..domain.key_generator import APIKeyGenerator


class SecureAPIKeyGenerator(APIKeyGenerator):
    def generate(self, size: int) -> str:
        return secrets.token_urlsafe(size)
