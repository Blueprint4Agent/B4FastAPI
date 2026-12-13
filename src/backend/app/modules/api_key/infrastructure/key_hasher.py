import hashlib
import hmac

from ..domain.key_hasher import APIKeyHasher


class HMACAPIKeyHasher(APIKeyHasher):
    def __init__(self, secret: str):
        self._secret = secret.encode("utf-8")

    def digest(self, raw: str) -> str:
        return hmac.new(self._secret, raw.encode("utf-8"), hashlib.sha256).hexdigest()
