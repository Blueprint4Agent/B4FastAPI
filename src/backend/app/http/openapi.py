"""Expose transport contracts that do not use ordinary JSON response models."""

from copy import deepcopy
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


def error_responses(
    *declared: str,
    client_codes: tuple[str, ...] = (),
    client_group: str | None = None,
    client_api_key: bool = False,
) -> dict[int, dict[str, Any]]:
    """Describe public errors and any additional models required by the pinned client."""
    shared = _group_codes(client_group) if client_group else client_codes
    variants = (*shared, *declared)
    groups = [_API_KEY_ERRORS, variants] if client_api_key else [variants]
    return _responses(groups, declared)


def _responses(
    groups: list[tuple[str, ...]], examples: tuple[str, ...]
) -> dict[int, dict[str, Any]]:
    result: dict[int, dict[str, Any]] = {}
    for group in groups:
        seen = set()
        for code in group:
            spec = HTTP_ERRORS[code]
            number = spec.status
            if number in seen:
                continue
            seen.add(number)
            model = _MODELS[spec.group]
            if number in result:
                result[number]["model"] |= model
                result[number].pop("content", None)
                continue
            description = {413: "Content Too Large", 422: "Unprocessable Content"}.get(
                number
            ) or HTTPStatus(number).phrase
            result[number] = {
                "model": model,
                "description": description,
                "content": {"application/json": {"example": _example(code)}},
            }
    for code in dict.fromkeys(examples):
        response = result[HTTP_ERRORS[code].status]
        media = response.setdefault("content", {}).setdefault("application/json", {})
        media.setdefault("examples", {})[code] = {
            "summary": code,
            "value": _example(code),
        }
    return result


def _add_auth_responses(route: APIRoute) -> None:
    """Follow nested dependencies, including admin and directory permission checks."""
    dependencies = get_flat_dependant(route.dependant, skip_repeats=True).dependencies
    calls = [dep.call for dep in dependencies]
    accepts_api_key = get_current_user in calls
    if accepts_api_key:
        groups = [_BEARER_ERRORS, _API_KEY_ERRORS]
    elif get_current_session_user in calls:
        groups = [_BEARER_ERRORS]
    else:
        return

    auth = _responses(groups, tuple(code for group in groups for code in group))
    for number, response in auth.items():
        existing = route.responses.get(number)
        if existing:
            media = response["content"]["application/json"]
            # The pinned client omits a single example for overlapping credential groups.
            if accepts_api_key or existing.get("model") != response["model"]:
                media.pop("example", None)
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


def swagger_schema(app: FastAPI) -> dict[str, Any]:
    """Use FastAPI response examples without the generated client's compatibility groups."""
    docs = deepcopy(app.openapi())
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods:
            operation = docs["paths"].get(route.path_format, {}).get(method.lower())
            if not operation:
                continue
            visible = operation["responses"]
            for number, response in route.responses.items():
                if not isinstance(number, int) or number < 400:
                    continue
                examples = response.get("content", {}).get("application/json", {}).get("examples")
                media = visible[str(number)]["content"]["application/json"]
                if examples:
                    media.pop("example", None)
                    media["examples"] = deepcopy(examples)
                elif number == 500:
                    media.pop("example", None)
                    media["schema"] = {"$ref": "#/components/schemas/InternalErrorResponse"}
                elif "example" in media:
                    del visible[str(number)]
            failure = visible.get("500")
            if failure:
                media = failure["content"]["application/json"]
                media.pop("example", None)
                media.setdefault("examples", {})["INTERNAL_ERROR"] = {
                    "summary": "INTERNAL_ERROR",
                    "value": INTERNAL_ERROR.copy(),
                }
    return docs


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
                # Named examples belong to Swagger. Keep the published client examples unchanged.
                for entry in operation["responses"].values():
                    entry.get("content", {}).get("application/json", {}).pop("examples", None)
                response = operation["responses"].setdefault(
                    str(status.HTTP_500_INTERNAL_SERVER_ERROR),
                    {"description": "Unexpected server error"},
                )
                content = response.setdefault("content", {}).setdefault("application/json", {})
                previous = content.get("schema")
                content["schema"] = (
                    {"anyOf": [previous, internal_ref]} if previous else internal_ref
                )
        return schema

    app.openapi = openapi
