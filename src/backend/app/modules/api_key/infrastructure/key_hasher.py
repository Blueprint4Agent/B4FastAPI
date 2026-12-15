import hashlib
import hmac

from app.config.runtime import session_config

from ..domain.key_hasher import APIKeyHasher


class HMACAPIKeyHasher(APIKeyHasher):
    def __init__(self):
        self._secret = session_config.SECRET_KEY.encode("utf-8")

    def digest(self, raw: str) -> str:
        return hmac.new(self._secret, raw.encode("utf-8"), hashlib.sha256).hexdigest()
