"""Expose transport contracts that do not use ordinary JSON response models."""

from http import HTTPStatus
from typing import Any, Literal

from fastapi import FastAPI, status
from fastapi.dependencies.utils import get_flat_dependant
from fastapi.routing import APIRoute
from fastapi.utils import create_model_field
from pydantic import BaseModel, Field, create_model

from app.common.events import RealtimeEvent
from app.http.dependencies.authentication import get_current_session_user, get_current_user
from app.http.exception_handlers import HTTP_ERRORS, INTERNAL_ERROR
from app.http.responses.cookies import refresh_cookie_names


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


_BEARER_ERRORS = ("INVALID_TOKEN", "USER_NOT_FOUND", "INSUFFICIENT_ROLE")
_API_KEY_ERRORS = ("API_KEY_INVALID", "API_KEY_USER_MISMATCH")


def error_responses(*codes: str) -> dict[int, dict[str, Any]]:
    """Group declared failures by status and keep one example for each code."""
    result: dict[int, dict[str, Any]] = {}
    for code in codes:
        spec = HTTP_ERRORS[code]
        number = spec.status
        model = _MODELS[spec.group]
        if number not in result:
            description = {413: "Content Too Large", 422: "Unprocessable Content"}.get(
                number
            ) or HTTPStatus(number).phrase
            result[number] = {
                "model": model,
                "description": description,
                "content": {"application/json": {"examples": {}}},
            }
        else:
            result[number]["model"] |= model
        result[number]["content"]["application/json"]["examples"][code] = {
            "summary": code,
            "value": _example(code),
        }
    return result


def _add_auth_responses(route: APIRoute) -> None:
    """Follow nested dependencies, including admin and directory permission checks."""
    dependencies = get_flat_dependant(route.dependant, skip_repeats=True).dependencies
    calls = [dep.call for dep in dependencies]
    if get_current_user in calls:
        auth = error_responses(*_BEARER_ERRORS, *_API_KEY_ERRORS)
    elif get_current_session_user in calls:
        auth = error_responses(*_BEARER_ERRORS)
    else:
        return

    for number, response in auth.items():
        existing = route.responses.get(number)
        if existing:
            media = response["content"]["application/json"]
            if existing.get("model"):
                response["model"] |= existing["model"]
            public = existing.get("content", {}).get("application/json", {}).get("examples", {})
            media["examples"] = {**public, **media["examples"]}

        # FastAPI has already built the route. Keep its serialization fields in sync.
        route.responses[number] = response
        route.response_fields[number] = create_model_field(
            name=f"Response_{number}_{route.unique_id}",
            type_=response["model"],
            mode="serialization",
        )


class InternalErrorResponse(BaseModel):
    error: Literal["INTERNAL_ERROR"]
    message: str


def register_openapi_contracts(app: FastAPI, stream_event: type[BaseModel]) -> None:

    for route in app.routes:
        if isinstance(route, APIRoute) and route.include_in_schema:
            _add_auth_responses(route)

    original_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = original_openapi()
        schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
        token, session = refresh_cookie_names()
        schemes["RefreshTokenCookie"] = {"type": "apiKey", "in": "cookie", "name": token}
        schemes["RefreshSessionCookie"] = {"type": "apiKey", "in": "cookie", "name": session}
        schemas = schema.setdefault("components", {}).setdefault("schemas", {})
        for model in (RealtimeEvent, stream_event, InternalErrorResponse):
            model_schema = model.model_json_schema(
                ref_template="#/components/schemas/{model}", mode="serialization"
            )
            for name, definition in model_schema.pop("$defs", {}).items():
                schemas.setdefault(name, definition)
            schemas[model.__name__] = model_schema

        # Unexpected failures keep the existing top-level error envelope. A domain
        # 500 and an unexpected 500 must both remain visible in the same response.
        internal_ref = {"$ref": "#/components/schemas/InternalErrorResponse"}
        for path in schema["paths"].values():
            for method, operation in path.items():
                if method not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                    continue
                response = operation["responses"].setdefault(
                    str(status.HTTP_500_INTERNAL_SERVER_ERROR),
                    {"description": "Unexpected server error"},
                )
                content = response.setdefault("content", {}).setdefault("application/json", {})
                content.setdefault("examples", {})["INTERNAL_ERROR"] = {
                    "summary": "INTERNAL_ERROR",
                    "value": INTERNAL_ERROR.copy(),
                }
                previous = content.get("schema")
                content["schema"] = (
                    {"anyOf": [previous, internal_ref]} if previous else internal_ref
                )
        return schema

    app.openapi = openapi
