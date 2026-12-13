from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.common.exceptions import DomainError
from app.core.error import (
    APIKeyErrorCode,
    APIKeyException,
    AuthErrorCode,
    AuthException,
    ServiceException,
    service_exception_to_http,
)
from app.core.observability.error_logging import exception_log_level
from app.core.observability.logging import get_logger
from app.modules.api_key.exceptions import APIKeyError
from app.modules.authorization.exceptions import CredentialOwnerMismatch
from app.modules.session.exceptions import InvalidAccessToken, MissingRefreshCredentials
from app.modules.verification.exceptions import InvalidEmailLink, InvalidResetLink

logger = get_logger("app.main")

MESSAGES = {
    InvalidAccessToken: "Invalid bearer token.",
    MissingRefreshCredentials: "Refresh token, session_id, and user_id are required.",
    InvalidEmailLink: "Invalid or expired email verification token.",
    InvalidResetLink: "Invalid or expired password reset token.",
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceException)
    async def service_exception_handler(request: Request, exc: ServiceException):
        http_exc = service_exception_to_http(exc)
        logger.log(
            exception_log_level(http_exc.status_code, error_code=exc.code.error),
            "Service exception handled globally (method=%s, path=%s, status=%s, code=%s).",
            request.method,
            request.url.path,
            http_exc.status_code,
            exc.code.error,
        )
        return JSONResponse(status_code=http_exc.status_code, content={"detail": http_exc.detail})

    @app.exception_handler(CredentialOwnerMismatch)
    @app.exception_handler(APIKeyError)
    async def api_key_exception_handler(
        request: Request, exc: APIKeyError | CredentialOwnerMismatch
    ):
        error = APIKeyException(APIKeyErrorCode[exc.code], details=exc.details)
        return await service_exception_handler(request, error)

    @app.exception_handler(DomainError)
    async def domain_exception_handler(request: Request, exc: DomainError):
        error = AuthException(
            AuthErrorCode[exc.code], message=MESSAGES.get(type(exc)), details=exc.details
        )
        return await service_exception_handler(request, error)

    @app.exception_handler(Exception)
    async def default_exception_handler(_request, _exc):
        if isinstance(_exc, HTTPException):
            logger.log(
                exception_log_level(_exc.status_code),
                "HTTP exception handled globally (status=%s, detail=%s).",
                _exc.status_code,
                _exc.detail,
            )
            return JSONResponse(status_code=_exc.status_code, content={"detail": _exc.detail})
        logger.exception("Unhandled server exception.")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."},
        )
