import hashlib
import hmac


class DemoAlias:
    def __init__(self, secret: str):
        self._secret = secret.encode()

    def __call__(self, user_id: int) -> str:
        return hmac.new(
            self._secret, f"admin-demo-user:{user_id}".encode(), hashlib.sha256
        ).hexdigest()[:12]
