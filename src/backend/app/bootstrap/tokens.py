"""Bind token contracts to the shared signing configuration."""

from datetime import timedelta

from app.core.config.settings import SETTINGS
from app.modules.session.domain.token import AccessTokenIssuer, TokenProvider
from app.modules.session.infrastructure.token_provider import JwtTokenProvider


def _provider(lifetime: timedelta | None = None) -> JwtTokenProvider:
    return JwtTokenProvider(
        SETTINGS.SECRET_KEY,
        SETTINGS.ALGORITHM,
        lifetime or timedelta(minutes=SETTINGS.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def access_token_issuer(lifetime: timedelta | None = None) -> AccessTokenIssuer:
    return _provider(lifetime)


def session_token_provider() -> TokenProvider:
    return _provider()
