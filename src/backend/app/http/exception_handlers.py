import logging
from dataclasses import dataclass
from urllib.parse import urlencode

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse

from app.common.exceptions import DomainError, InvalidField
from app.common.logging import get_logger
from app.usecases.oauth.complete_login import failure_destination

logger = get_logger("app.main")


@dataclass(frozen=True)
class ErrorSpec:
    group: str
    status: int
    message: str


HTTP_ERRORS = {
    "CSRF_INVALID": ErrorSpec("Auth", status.HTTP_403_FORBIDDEN, "Missing or invalid CSRF token."),
    "PASSWORD_CHANGE_CODE_INVALID": ErrorSpec(
        "Auth",
        status.HTTP_400_BAD_REQUEST,
        "The password change code is invalid, expired or locked.",
    ),
    "PASSWORD_CHANGE_CODE_THROTTLED": ErrorSpec(
        "Auth",
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Wait before requesting another password change code.",
    ),
    "PASSWORD_CHANGE_CODE_SEND_FAILED": ErrorSpec(
        "Auth", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to queue the password change code."
    ),
    "PASSWORD_CHANGE_FAILED": ErrorSpec(
        "Auth",
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Unable to change the password. Request a new code and retry.",
    ),
    "ACCOUNT_BILLING_REVIEW_REQUIRED": ErrorSpec(
        "Auth",
        status.HTTP_409_CONFLICT,
        "Contact the operator to reconcile subscriptions before deleting this account.",
    ),
    "ACCOUNT_DELETE_CODE_INVALID": ErrorSpec(
        "Auth",
        status.HTTP_400_BAD_REQUEST,
        "The deletion code is invalid, expired or locked. Request a new code after the cooldown.",
    ),
    "ACCOUNT_DELETE_CODE_THROTTLED": ErrorSpec(
        "Auth", status.HTTP_429_TOO_MANY_REQUESTS, "Wait before requesting another deletion code."
    ),
    "ACCOUNT_DELETE_CODE_SEND_FAILED": ErrorSpec(
        "Auth",
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Unable to queue the deletion code. Try again later.",
    ),
    "ACCOUNT_DELETE_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to delete account."
    ),
    "ACCOUNT_DELETE_CONFIRMATION_REQUIRED": ErrorSpec(
        "Auth", status.HTTP_400_BAD_REQUEST, "Enter your current email to confirm deletion."
    ),
    "LAST_ADMIN_REQUIRED": ErrorSpec(
        "Auth",
        status.HTTP_409_CONFLICT,
        "Assign another active administrator before deleting this account.",
    ),
    "ADMIN_USERS_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to load the user directory."
    ),
    "SIGNUP_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create the user account."
    ),
    "EMAIL_ALREADY_EXISTS": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "User with this email already exists."
    ),
    "INVALID_CREDENTIALS": ErrorSpec(
        "Auth", status.HTTP_401_UNAUTHORIZED, "Incorrect email or password."
    ),
    "ACCOUNT_LOCKED": ErrorSpec("Auth", status.HTTP_423_LOCKED, "Account is temporarily locked."),
    "EMAIL_NOT_VERIFIED": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "Email verification is required."
    ),
    "LOGIN_DISABLED": ErrorSpec("Auth", status.HTTP_403_FORBIDDEN, "Login is currently disabled."),
    "EMAIL_DISABLED": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "Email-based features are disabled."
    ),
    "INVALID_TOKEN": ErrorSpec("Auth", status.HTTP_401_UNAUTHORIZED, "Invalid refresh token."),
    "INSUFFICIENT_ROLE": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "User does not have enough permissions."
    ),
    "USER_NOT_FOUND": ErrorSpec("Auth", status.HTTP_404_NOT_FOUND, "User not found."),
    "PROFILE_PHOTO_INVALID": ErrorSpec(
        "Auth", status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid profile image."
    ),
    "PROFILE_PHOTO_TOO_LARGE": ErrorSpec(
        "Auth", status.HTTP_413_CONTENT_TOO_LARGE, "Profile image exceeds the upload limit."
    ),
    "PROFILE_PHOTO_UNAVAILABLE": ErrorSpec(
        "Auth", status.HTTP_503_SERVICE_UNAVAILABLE, "Profile image storage is unavailable."
    ),
    "PROFILE_PHOTO_NOT_FOUND": ErrorSpec(
        "Auth", status.HTTP_404_NOT_FOUND, "Profile image not found."
    ),
    "PROFILE_PHOTO_CONFLICT": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "Profile image changed; refresh and try again."
    ),
    "PROFILE_UPDATE_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to update profile."
    ),
    "OAUTH_PROVIDER_NOT_ENABLED": ErrorSpec(
        "Auth", status.HTTP_400_BAD_REQUEST, "The requested OAuth provider is not enabled."
    ),
    "OAUTH_PROVIDER_CONFIG_INVALID": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "OAuth provider configuration is invalid."
    ),
    "OAUTH_IDENTITY_CONFLICT": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "OAuth identity is already linked to another user."
    ),
    "OAUTH_SIGNUP_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create OAuth user account."
    ),
    "OAUTH_PROVIDER_REQUEST_FAILED": ErrorSpec(
        "Auth", status.HTTP_502_BAD_GATEWAY, "OAuth provider request failed."
    ),
    "API_KEY_INVALID": ErrorSpec("APIKey", status.HTTP_401_UNAUTHORIZED, "Invalid API key."),
    "API_KEY_USER_MISMATCH": ErrorSpec(
        "APIKey", status.HTTP_403_FORBIDDEN, "API key does not belong to the authenticated user."
    ),
    "API_KEY_CREATE_FAILED": ErrorSpec(
        "APIKey", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create API key."
    ),
    "API_KEY_NAME_ALREADY_EXISTS": ErrorSpec(
        "APIKey", status.HTTP_409_CONFLICT, "API key name already exists."
    ),
    "API_KEY_NOT_FOUND": ErrorSpec("APIKey", status.HTTP_404_NOT_FOUND, "API key not found."),
    "API_KEY_UPDATE_FAILED": ErrorSpec(
        "APIKey", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to update API key state."
    ),
    "ADMIN_DEMO_DISABLED": ErrorSpec("Admin", status.HTTP_404_NOT_FOUND, "Demo is not available."),
    "ADMIN_DEMO_FAILED": ErrorSpec(
        "Admin", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to load demo data."
    ),
    "ADMIN_STATUS_FAILED": ErrorSpec(
        "Admin", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to inspect server status."
    ),
    "BILLING_WEBHOOK_INVALID": ErrorSpec(
        "Billing", status.HTTP_400_BAD_REQUEST, "Invalid billing webhook."
    ),
    "BILLING_WEBHOOK_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Billing webhook is not configured."
    ),
    "BILLING_DISABLED": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Billing is not configured."
    ),
    "BILLING_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_502_BAD_GATEWAY, "Payment provider is temporarily unavailable."
    ),
    "BILLING_PLAN_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Subscription plan is not configured."
    ),
    "BILLING_CHECKOUT_CONFLICT": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "An existing subscription or another checkout requires attention.",
    ),
    "BILLING_CHANGE_CONFLICT": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "Subscription changed. Refresh before confirming again.",
    ),
    "BILLING_METHOD_REQUIRED": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "Choose another default payment method before removing this one.",
    ),
    "BILLING_NOT_FOUND": ErrorSpec(
        "Billing", status.HTTP_404_NOT_FOUND, "Billing resource not found."
    ),
    "BILLING_RECONCILIATION_REQUIRED": ErrorSpec(
        "Billing", status.HTTP_409_CONFLICT, "Customer setup requires operator reconciliation."
    ),
    "INBOX_NOT_FOUND": ErrorSpec("Inbox", status.HTTP_404_NOT_FOUND, "Notification not found."),
    "INQUIRY_NOT_FOUND": ErrorSpec("Inquiry", status.HTTP_404_NOT_FOUND, "Inquiry not found."),
    "INQUIRY_CLOSED": ErrorSpec("Inquiry", status.HTTP_409_CONFLICT, "This inquiry is closed."),
    "INQUIRY_THREAD_FULL": ErrorSpec(
        "Inquiry", status.HTTP_409_CONFLICT, "Start a new inquiry to continue."
    ),
}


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


INTERNAL_ERROR = {"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."}


def _internal_error() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=INTERNAL_ERROR,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(_request: Request, exc: RequestValidationError):
        # Pydantic input and context may contain credentials or the entire request body.
        errors = []
        for error in exc.errors():
            cause = error.get("ctx", {}).get("error")
            message = cause.public_message if isinstance(cause, InvalidField) else error["msg"]
            errors.append({"type": error["type"], "loc": error["loc"], "msg": message})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": errors}
        )

    @app.exception_handler(InvalidField)
    async def invalid_field_handler(_request: Request, exc: InvalidField):
        error = {
            "type": "value_error",
            "loc": ["body", exc.field, *exc.path],
            "msg": exc.public_message,
        }
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": [error]}
        )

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
            return RedirectResponse(f"{failure_destination()}?{urlencode(detail)}")
        if spec.group in {"Auth", "APIKey"} and exc.details is not None:
            detail["details"] = exc.details
        return JSONResponse(status_code=spec.status, content={"detail": detail})

    @app.exception_handler(Exception)
    async def default_exception_handler(_request: Request, _exc: Exception):
        logger.exception("Unhandled server exception.")
        return _internal_error()
