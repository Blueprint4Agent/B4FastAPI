"""HTTP status and error examples shared by the handler, OpenAPI and Swagger."""

from collections.abc import Callable, Iterable, Iterator
from copy import deepcopy
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, status
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import get_dependant
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, create_model

from app.common.usecase import errors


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


class ErrorDetail(BaseModel):
    error: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    detail: ErrorDetail


def _group_codes(group: str) -> tuple[str, ...]:
    return tuple(code for code, spec in HTTP_ERRORS.items() if spec.group == group)


def _response_model(example: str) -> type[ErrorResponse]:
    # Keep the component names and enum order used by existing generated clients.
    group = HTTP_ERRORS[example].group
    detail = create_model(
        f"{group}ErrorDetail",
        __base__=ErrorDetail,
        error=(str, Field(json_schema_extra={"enum": _group_codes(group), "example": example})),
    )
    return create_model(f"{group}ErrorResponse", __base__=ErrorResponse, detail=(detail, ...))


_MODELS = {
    HTTP_ERRORS[key].group: _response_model(key)
    for key in (
        "INVALID_TOKEN",
        "API_KEY_NOT_FOUND",
        "ADMIN_STATUS_FAILED",
        "BILLING_DISABLED",
        "INBOX_NOT_FOUND",
        "INQUIRY_NOT_FOUND",
    )
}


def _example(code: str) -> dict[str, Any]:
    detail: dict[str, Any] = {"error": code, "message": HTTP_ERRORS[code].message}
    if code == "ACCOUNT_LOCKED":
        detail["details"] = {"remaining_seconds": 120}
    return {"detail": detail}


def _responses(codes: Iterable[str]) -> dict[int, dict[str, Any]]:
    result = {}
    for code in codes:
        spec = HTTP_ERRORS[code]
        if spec.status in result:
            continue
        description = {413: "Content Too Large", 422: "Unprocessable Content"}.get(
            spec.status
        ) or HTTPStatus(spec.status).phrase
        result[spec.status] = {
            "model": _MODELS[spec.group],
            "description": description,
            "content": {"application/json": {"example": _example(code)}},
        }
    return result


def current_user_error_responses(*groups: Iterable[str]) -> dict[int, dict[str, Any]]:
    """Combine different error models when credentials and operations share a status."""
    result = {}
    for codes in (
        ("INVALID_TOKEN", "USER_NOT_FOUND", "INSUFFICIENT_ROLE"),
        ("API_KEY_INVALID", "API_KEY_USER_MISMATCH"),
        *groups,
    ):
        for status_code, entry in _responses(codes).items():
            if status_code in result:
                entry = {
                    "description": entry["description"],
                    "model": result[status_code]["model"] | entry["model"],
                }
            result[status_code] = entry
    return result


def authenticated_group(group: str) -> dict[int, dict[str, Any]]:
    """Preserve broad client schemas on endpoints with no group-specific failures."""
    return current_user_error_responses(_group_codes(group))


def errors_from(operation: Callable):
    return errors(*operation.error_codes)


def _codes(node: Dependant) -> Iterator[str]:
    yield from getattr(node.call, "error_codes", ())
    for child in node.dependencies:
        yield from _codes(child)


# These groups are part of the existing generated-client contract. Swagger narrows
# their examples to the individual operation and actual credential dependencies.
PASSWORD_ERRORS = (
    "INVALID_CREDENTIALS",
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "PASSWORD_CHANGE_CODE_INVALID",
    "PASSWORD_CHANGE_CODE_THROTTLED",
    "PASSWORD_CHANGE_CODE_SEND_FAILED",
    "PASSWORD_CHANGE_FAILED",
)
PHOTO_ERRORS = (
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
    "PROFILE_PHOTO_NOT_FOUND",
    "PROFILE_PHOTO_CONFLICT",
    "PROFILE_UPDATE_FAILED",
)


def _contract(node: Dependant):
    operation = getattr(node.call, "error_codes", ())
    dependencies = tuple(
        dict.fromkeys(code for child in node.dependencies for code in _codes(child))
    )
    groups = {HTTP_ERRORS[code].group for code in operation}
    if "Billing" in groups:
        return (
            authenticated_group("Billing") if dependencies else _responses(_group_codes("Billing"))
        )
    if "Admin" in groups:
        if "INSUFFICIENT_ROLE" in operation:
            return current_user_error_responses(operation)
        return _responses(operation)
    if "Inquiry" in groups:
        return current_user_error_responses(
            _group_codes("Inquiry") + tuple(key for key in operation if key == "INSUFFICIENT_ROLE")
        )
    if "Inbox" in groups:
        return current_user_error_responses(operation)
    mixed = "API_KEY_INVALID" in dependencies
    if any(code.startswith("PASSWORD_CHANGE_") for code in operation):
        operation = PASSWORD_ERRORS
        mixed = True
    elif any(code.startswith("PROFILE_PHOTO_") for code in operation):
        operation = PHOTO_ERRORS
    elif (
        "ACCOUNT_DELETE_CODE_INVALID" in operation
        and "ACCOUNT_BILLING_REVIEW_REQUIRED" not in operation
    ):
        mixed = True
    elif "OAUTH_PROVIDER_CONFIG_INVALID" in operation:
        operation = (*operation, "OAUTH_PROVIDER_NOT_ENABLED")
    if not mixed:
        return _responses((*dependencies, *operation))
    return current_user_error_responses(
        (key for key in operation if HTTP_ERRORS[key].group == "Auth"),
        (key for key in operation if HTTP_ERRORS[key].group == "APIKey"),
    )


class AccountRoute(APIRoute):
    def __init__(self, path: str, endpoint: Callable, **kwargs: Any):
        if not kwargs.get("responses") or all(int(status) < 400 for status in kwargs["responses"]):
            dependency = get_dependant(path=path, call=endpoint)
            kwargs["responses"] = {**_contract(dependency), **(kwargs.get("responses") or {})}
        super().__init__(path, endpoint, **kwargs)


def swagger_schema(app: FastAPI) -> dict[str, Any]:
    """Enrich the Swagger presentation without mutating FastAPI's cached client schema."""
    schema = deepcopy(app.openapi())
    for route in app.routes:
        if not isinstance(route, AccountRoute):
            continue
        for method in route.methods:
            responses = schema["paths"][route.path_format][method.lower()]["responses"]
            declared = set()
            for key in dict.fromkeys(_codes(route.dependant)):
                status = str(HTTP_ERRORS[key].status)
                declared.add(status)
                media = responses[status]["content"]["application/json"]
                media.pop("example", None)
                media.setdefault("examples", {})[key] = {"summary": key, "value": _example(key)}
            # Legacy response groups cover multiple operations. Keep framework
            # validation and unexpected failures even when no workflow declares them.
            for status, response in list(responses.items()):
                if status in declared or int(status) < 400:
                    continue
                media = response.get("content", {}).get("application/json", {})
                if status == "500":
                    media.pop("example", None)
                    media["schema"] = {"$ref": "#/components/schemas/InternalErrorResponse"}
                elif "example" in media:
                    del responses[status]
    return schema
