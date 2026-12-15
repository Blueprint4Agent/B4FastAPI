"""Build Swagger examples from the selected workflow and its FastAPI dependencies."""

from collections.abc import Callable, Iterator
from copy import deepcopy
from typing import Any

from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import get_dependant
from fastapi.routing import APIRoute

from app.common.usecase import errors
from app.routers.errors import (
    APIKeyErrorCode,
    AuthErrorCode,
    api_key_error_responses,
    auth_error_responses,
)
from app.routers.errors.admin_exception import AdminErrorCode, admin_error_responses
from app.routers.errors.billing_exception import BillingErrorCode, billing_error_responses
from app.routers.errors.inbox_exception import InboxErrorCode, inbox_error_responses
from app.routers.errors.inquiry_exception import InquiryErrorCode, inquiry_error_responses
from app.routers.errors.response_contracts import current_user_error_responses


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
    if getattr(node.call, "__module__", None) == "app.routers.v1.billing_webhook":
        return billing_error_responses()
    if getattr(node.call, "__module__", None) in {
        "app.routers.v1.billing_catalog",
        "app.routers.v1.billing_invoices",
        "app.routers.v1.billing_portal",
        "app.routers.v1.billing_account",
        "app.routers.v1.billing_subscription",
    }:
        return current_user_error_responses(billing_error_responses())
    operation = getattr(node.call, "error_codes", ())
    if getattr(node.call, "__module__", None) == "app.routers.v1.admin":
        group = admin_error_responses(
            *(
                AdminErrorCode[key.removeprefix("ADMIN_")]
                for key in operation
                if key.startswith("ADMIN_")
            )
        )
        if "INSUFFICIENT_ROLE" in operation:
            group.update(auth_error_responses(AuthErrorCode.INSUFFICIENT_ROLE))
            return current_user_error_responses(group)
        return group
    dependencies = list(
        dict.fromkeys(code for child in node.dependencies for code in _codes(child))
    )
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
    # Preserve the exported response group while Swagger shows each operation's errors.
    if any(key.startswith("INQUIRY_") for key in operation) or (
        "USER_NOT_FOUND" in operation and node.call.__module__ == "app.routers.v1.inquiry"
    ):
        group = inquiry_error_responses(*InquiryErrorCode)
        if "INSUFFICIENT_ROLE" in operation:
            group.update(auth_error_responses(AuthErrorCode.INSUFFICIENT_ROLE))
        return current_user_error_responses(group)
    if "INBOX_NOT_FOUND" in operation:
        return current_user_error_responses(inbox_error_responses(InboxErrorCode.NOT_FOUND))
    if not mixed:
        return auth_error_responses(*(AuthErrorCode[key] for key in (*dependencies, *operation)))
    auth = auth_error_responses(
        *(AuthErrorCode[key] for key in operation if key in AuthErrorCode.__members__)
    )
    keys = api_key_error_responses(
        *(APIKeyErrorCode[key] for key in operation if key in APIKeyErrorCode.__members__)
    )
    return current_user_error_responses(auth, keys)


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
                if key == "INBOX_NOT_FOUND":
                    entry = inbox_error_responses(InboxErrorCode.NOT_FOUND)
                elif key.startswith("INQUIRY_"):
                    entry = inquiry_error_responses(InquiryErrorCode[key.removeprefix("INQUIRY_")])
                elif (
                    key.startswith("ADMIN_")
                    and key.removeprefix("ADMIN_") in AdminErrorCode.__members__
                ):
                    entry = admin_error_responses(AdminErrorCode[key.removeprefix("ADMIN_")])
                elif key in BillingErrorCode.__members__:
                    entry = billing_error_responses(BillingErrorCode[key])
                elif key in AuthErrorCode.__members__:
                    entry = auth_error_responses(AuthErrorCode[key])
                else:
                    entry = api_key_error_responses(APIKeyErrorCode[key])
                for status, spec in entry.items():
                    declared.add(str(status))
                    media = responses[str(status)]["content"]["application/json"]
                    media.pop("example", None)
                    example = spec["content"]["application/json"]["example"]
                    media.setdefault("examples", {})[key] = {"summary": key, "value": example}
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
