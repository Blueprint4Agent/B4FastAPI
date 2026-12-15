from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse

from app.common.exceptions import DomainError
from app.common.logging import get_logger
from app.modules.admin.exceptions import AdminError
from app.modules.api_key.exceptions import APIKeyError
from app.modules.authorization.exceptions import CredentialOwnerMismatch, CredentialsRequired
from app.modules.billing.exceptions import BillingError
from app.modules.inbox.exceptions import InboxItemNotFound
from app.modules.inquiry.exceptions import InquiryError
from app.modules.oauth.exceptions import (
    IncompleteProfile,
    InvalidState,
    MissingCallbackParameters,
    TokenExchangeFailed,
    UnverifiedEmail,
)
from app.modules.session.exceptions import InvalidAccessToken, MissingRefreshCredentials
from app.modules.verification.exceptions import InvalidEmailLink, InvalidResetLink
from app.routers.errors import (
    APIKeyErrorCode,
    APIKeyException,
    AuthErrorCode,
    AuthException,
    ServiceException,
    service_exception_to_http,
)
from app.routers.errors.admin_exception import AdminErrorCode, AdminException
from app.routers.errors.billing_exception import BillingErrorCode, BillingException
from app.routers.errors.error_logging import exception_log_level
from app.routers.errors.inbox_exception import InboxErrorCode, InboxException
from app.routers.errors.inquiry_exception import InquiryErrorCode, InquiryException
from app.usecases import oauth

logger = get_logger("app.main")

OAUTH_MESSAGES = {
    InvalidState: "Invalid OAuth state.",
    TokenExchangeFailed: "OAuth token exchange failed.",
    IncompleteProfile: "OAuth profile payload is incomplete.",
    UnverifiedEmail: "OAuth email is not verified.",
}
MESSAGES = {
    CredentialsRequired: "Bearer token or API key is required.",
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
        route = getattr(request.scope.get("route"), "name", None)
        if route == "oauth_callback" and isinstance(exc, AuthException):
            destination = oauth.failure_destination()
            query = urlencode({"error": exc.code.error, "message": exc.message})
            return RedirectResponse(f"{destination}?{query}")
        response = JSONResponse(
            status_code=http_exc.status_code, content={"detail": http_exc.detail}
        )
        return response

    @app.exception_handler(CredentialOwnerMismatch)
    @app.exception_handler(APIKeyError)
    async def api_key_exception_handler(
        request: Request, exc: APIKeyError | CredentialOwnerMismatch
    ):
        error = APIKeyException(APIKeyErrorCode[exc.code], details=exc.details)
        return await service_exception_handler(request, error)

    @app.exception_handler(InboxItemNotFound)
    async def inbox_exception_handler(request: Request, exc: InboxItemNotFound):
        return await service_exception_handler(request, InboxException(InboxErrorCode.NOT_FOUND))

    @app.exception_handler(InquiryError)
    async def inquiry_exception_handler(request: Request, exc: InquiryError):
        code = InquiryErrorCode[exc.code.removeprefix("INQUIRY_")]
        return await service_exception_handler(request, InquiryException(code))

    @app.exception_handler(AdminError)
    async def admin_exception_handler(request: Request, exc: AdminError):
        code = AdminErrorCode[exc.code.removeprefix("ADMIN_")]
        return await service_exception_handler(request, AdminException(code))

    @app.exception_handler(BillingError)
    async def billing_exception_handler(request: Request, exc: BillingError):
        return await service_exception_handler(
            request, BillingException(BillingErrorCode[exc.code])
        )

    @app.exception_handler(DomainError)
    async def domain_exception_handler(request: Request, exc: DomainError):
        message = MESSAGES.get(type(exc)) or OAUTH_MESSAGES.get(type(exc))
        if isinstance(exc, MissingCallbackParameters):
            message = f"OAuth callback requires code and state (provider={request.path_params['provider']})."
        error = AuthException(AuthErrorCode[exc.code], message=message, details=exc.details)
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
