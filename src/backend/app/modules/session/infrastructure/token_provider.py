import secrets
from datetime import UTC, datetime, timedelta

from jose import jwt

from ..domain.token import AccessTokenIssuer, TokenProvider


class JwtTokenProvider(TokenProvider, AccessTokenIssuer):
    def __init__(self, secret: str, algorithm: str, lifetime: timedelta):
        self._secret = secret
        self._algorithm = algorithm
        self._lifetime = lifetime

    def access_token(self, subject: str, email: str) -> str:
        payload = {"sub": subject, "email": email, "exp": datetime.now(UTC) + self._lifetime}
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def issue(self, user_id: int, email: str) -> tuple[str, str]:
        return self.access_token(str(user_id), email), secrets.token_urlsafe(32)
