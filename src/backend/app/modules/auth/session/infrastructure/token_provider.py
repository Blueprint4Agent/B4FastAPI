import secrets
from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt

from app.config.runtime import session_config

from ..domain.token import TokenProvider


class JwtTokenProvider(TokenProvider):
    def __init__(
        self,
        secret: str | None = None,
        algorithm: str | None = None,
        lifetime: timedelta | None = None,
    ):
        self._secret = session_config.SECRET_KEY if secret is None else secret
        self._algorithm = session_config.ALGORITHM if algorithm is None else algorithm
        self._lifetime = (
            timedelta(minutes=session_config.ACCESS_TOKEN_EXPIRE_MINUTES)
            if lifetime is None
            else lifetime
        )

    def access_token(self, subject: str, email: str) -> str:
        payload = {"sub": subject, "email": email, "exp": datetime.now(UTC) + self._lifetime}
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def issue(self, user_id: int, email: str) -> tuple[str, str]:
        return self.access_token(str(user_id), email), self.refresh_token()

    def refresh_token(self) -> str:
        return secrets.token_urlsafe(32)

    def subject(self, token: str) -> int | None:
        try:
            claims = jwt.decode(token, self._secret, algorithms=[self._algorithm])
            return int(claims.get("sub"))
        except (JWTError, TypeError, ValueError):
            return None

    def session_id(self) -> str:
        return secrets.token_urlsafe(24)
