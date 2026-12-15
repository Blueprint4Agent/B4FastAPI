import logging
from urllib.parse import urlencode

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, RedirectResponse

from app.common.exceptions import DomainError
from app.common.logging import get_logger
from app.routers.error_contracts import HTTP_ERRORS
from app.usecases import oauth

logger = get_logger("app.main")

_SECURITY_ERROR_CODES = {
    "INVALID_CREDENTIALS",
    "INVALID_TOKEN",
    "ACCOUNT_LOCKED",
    "INSUFFICIENT_ROLE",
    "OAUTH_IDENTITY_CONFLICT",
    "API_KEY_INVALID",
    "API_KEY_USER_MISMATCH",
}


def exception_log_level(status_code: int, *, error_code: str) -> int:
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        return logging.ERROR
    if error_code in _SECURITY_ERROR_CODES or status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        return logging.WARNING
    if status.HTTP_400_BAD_REQUEST <= status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
        return logging.INFO
    return logging.ERROR


def _internal_error() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_exception_handler(request: Request, exc: DomainError):
        spec = HTTP_ERRORS.get(exc.code)
        if spec is None:
            logger.error("Unmapped domain error (%s).", type(exc).__name__)
            return _internal_error()
        logger.log(
            exception_log_level(spec.status, error_code=exc.code),
            "Domain error handled (method=%s, path=%s, status=%s, code=%s).",
            request.method,
            request.url.path,
            spec.status,
            exc.code,
        )
        message = exc.public_message or spec.message
        detail: dict[str, object] = {"error": exc.code, "message": message}
        if (
            getattr(request.scope.get("route"), "name", None) == "oauth_callback"
            and spec.group == "Auth"
        ):
            return RedirectResponse(f"{oauth.failure_destination()}?{urlencode(detail)}")
        if spec.group in {"Auth", "APIKey"} and exc.details is not None:
            detail["details"] = exc.details
        return JSONResponse(status_code=spec.status, content={"detail": detail})

    @app.exception_handler(Exception)
    async def default_exception_handler(_request: Request, _exc: Exception):
        logger.exception("Unhandled server exception.")
        return _internal_error()
