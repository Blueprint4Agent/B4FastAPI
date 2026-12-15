import hashlib
import hmac

from app.config.runtime import session_config

from ..domain.ports import UserAlias


class DemoAlias(UserAlias):
    def __init__(self):
        self._secret = session_config.SECRET_KEY.encode()

    def __call__(self, user_id: int) -> str:
        return hmac.new(
            self._secret, f"admin-demo-user:{user_id}".encode(), hashlib.sha256
        ).hexdigest()[:12]
