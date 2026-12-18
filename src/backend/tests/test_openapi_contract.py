"""Regression checks for the public contract used by alternative backends."""

import inspect
import json
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.http.dependencies.authentication import (
    AdminUser,
    CurrentUser,
    DirectoryUser,
    SessionUser,
    get_current_user,
)
from app.http.exception_handlers import register_exception_handlers
from app.http.openapi import register_openapi_contracts
from app.http.responses.cookies import RefreshSession
from app.http.responses.sse import encode_sse_event
from app.infrastructure.realtime.events import build_realtime_event
from app.main import create_app
from app.modules.user.profile.exceptions import ProfileUpdateFailed
from app.routers.v1.auth import me
from app.routers.v1.events import RealtimeStreamEvent
from app.usecases.health.get_readiness import Readiness

pytestmark = pytest.mark.api_test


@pytest.fixture
def contract_app():
    return create_app()


def test_routes_declare_concrete_return_types(contract_app):
    """Cookie decorators need the session before FastAPI filters the JSON response."""
    for route in contract_app.routes:
        if not isinstance(route, APIRoute) or not route.include_in_schema:
            continue
        annotation = inspect.signature(route.endpoint).return_annotation
        assert annotation not in (inspect.Signature.empty, object, Any), route.path
        if route.path in {"/api/v1/auth/login", "/api/v1/auth/refresh"}:
            assert annotation is RefreshSession, route.path
        elif route.response_model is not None:
            assert annotation is route.response_model, route.path


def test_v1_route_groups_are_mounted_once(contract_app):
    """Verify the HTTP groups, including the two distinct admin prefixes."""
    operations = [
        (method, route.path)
        for route in contract_app.routes
        if route.path.startswith("/api/v1/")
        for method in route.methods
    ]
    assert len(operations) == len(set(operations))
    assert {
        ("POST", "/api/v1/auth/login"),
        ("POST", "/api/v1/auth/signup"),
        ("GET", "/api/v1/auth/admin/users"),
        ("GET", "/api/v1/admin/status"),
        ("GET", "/api/v1/billing/plans"),
        ("GET", "/api/v1/api-keys"),
        ("GET", "/api/v1/inquiries"),
    } <= set(operations)


def test_openapi_references_resolve_and_generation_is_cached(contract_app):
    """Scenario: all shared event/error references resolve in the exported contract."""
    schema = contract_app.openapi()

    def visit(value):
        if isinstance(value, dict):
            reference = value.get("$ref")
            if reference and reference.startswith("#/"):
                target = schema
                for part in reference[2:].split("/"):
                    target = target[part.replace("~1", "/").replace("~0", "~")]
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(schema)
    assert contract_app.openapi() == schema


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/v1/auth/me", None),
        ("PATCH", "/api/v1/auth/me", {"name": "Tester"}),
        ("POST", "/api/v1/auth/logout", None),
        ("GET", "/api/v1/auth/admin/user-role-stats", None),
        ("GET", "/api/v1/auth/admin/users", None),
        ("GET", "/api/v1/api-keys", None),
        ("POST", "/api/v1/api-keys", {"name": "test"}),
        ("DELETE", "/api/v1/api-keys/1", None),
        ("PATCH", "/api/v1/api-keys/1/status", {"enabled": False}),
        ("GET", "/api/v1/events/stream", None),
    ],
)
def test_protected_routes_document_actual_auth_failures(contract_app, method, path, body):
    """Scenario: every protected endpoint exposes auth and API-key error alternatives."""
    # Given: the full router chain with no credentials, without starting infrastructure.
    client = TestClient(contract_app)
    # When: a protected route is requested.
    response = client.request(method, path, json=body)
    # Then: the actual failure and both authentication schemes are documented.
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "INVALID_TOKEN"
    schema_path = path.replace("/api-keys/1", "/api-keys/{api_key_id}")
    operation = contract_app.openapi()["paths"][schema_path][method.lower()]
    responses = operation["responses"]
    assert {"401", "403", "404"} <= responses.keys()
    auth_schema = responses["401"]["content"]["application/json"]["schema"]
    assert {entry["$ref"] for entry in auth_schema["anyOf"]} == {
        "#/components/schemas/AuthErrorResponse",
        "#/components/schemas/APIKeyErrorResponse",
    }


@pytest.mark.parametrize(
    ("status", "database", "http_status"), [("ok", "ok", 200), ("degraded", "failed", 503)]
)
def test_readiness_contract_matches_runtime(
    contract_app, monkeypatch, status, database, http_status
):
    """Both readiness outcomes share the same response model."""
    checks = {"database": database, "redis": "ok"}
    monkeypatch.setattr("app.main.get_readiness", AsyncMock(return_value=Readiness(status, checks)))

    response = TestClient(contract_app).get("/health/ready")

    assert response.status_code == http_status
    assert response.json() == {"status": status, "checks": checks}
    operation = contract_app.openapi()["paths"]["/health/ready"]["get"]
    assert operation["responses"][str(http_status)]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ReadinessResponse"
    }


def test_sse_and_oauth_describe_the_actual_transport(contract_app):
    """Scenario: streams and OAuth redirects are not described as successful JSON responses."""
    paths = contract_app.openapi()["paths"]
    stream = paths["/api/v1/events/stream"]["get"]
    content = stream["responses"]["200"]["content"]
    assert set(content) == {"text/event-stream"}
    assert content["text/event-stream"]["schema"] == {"type": "string"}
    assert content["text/event-stream"]["x-sse-event-schema"]["$ref"].endswith(
        "/RealtimeStreamEvent"
    )
    assert any(p["name"] == "last-event-id" for p in stream["parameters"])
    for suffix in ("start", "callback"):
        responses = paths[f"/api/v1/auth/oauth/{{provider}}/{suffix}"]["get"]["responses"]
        assert "200" not in responses
        assert "307" in responses
        assert "content" not in responses["307"]


def test_domain_and_unexpected_errors_preserve_both_envelopes(
    contract_app, sample_user, monkeypatch
):
    """Scenario: a domain 500 and an unexpected 500 retain their distinct existing payloads."""

    failure = AsyncMock(
        side_effect=[
            ProfileUpdateFailed(),
            RuntimeError("test failure"),
        ]
    )
    monkeypatch.setattr(me.UpdateProfile, "execute", failure)
    contract_app.dependency_overrides[get_current_user] = lambda: sample_user
    client = TestClient(contract_app, raise_server_exceptions=False)
    # When: domain and unexpected failures occur on the same endpoint.
    domain = client.patch("/api/v1/auth/me", json={"name": "Tester"})
    unexpected = client.patch("/api/v1/auth/me", json={"name": "Tester"})
    # Then: neither wire shape is silently changed or omitted from the schema.
    assert domain.status_code == unexpected.status_code == 500
    assert domain.json()["detail"]["error"] == "PROFILE_UPDATE_FAILED"
    assert unexpected.json()["error"] == "INTERNAL_ERROR"
    response = contract_app.openapi()["paths"]["/api/v1/auth/me"]["patch"]["responses"]["500"]
    assert len(response["content"]["application/json"]["schema"]["anyOf"]) == 2
    paths = client.get("/openapi.json").json()["paths"]
    examples = paths["/api/v1/auth/me"]["patch"]["responses"]["500"]["content"]["application/json"][
        "examples"
    ]
    assert examples["PROFILE_UPDATE_FAILED"]["value"] == domain.json()
    assert examples["INTERNAL_ERROR"]["value"] == unexpected.json()


@pytest.mark.parametrize("principal", [CurrentUser, SessionUser, AdminUser, DirectoryUser])
def test_auth_responses_follow_dependencies_without_route_declarations(principal):
    """A new endpoint inherits its direct or nested credential requirements."""
    app = FastAPI()

    @app.get("/protected")
    async def protected(user: principal):
        return {}

    @app.get("/public")
    async def public():
        return {}

    register_openapi_contracts(app, RealtimeStreamEvent)
    paths = app.openapi()["paths"]
    responses = paths["/protected"]["get"]["responses"]
    assert {"401", "403", "404"}.isdisjoint(paths["/public"]["get"]["responses"])
    expected = {"401": {"INVALID_TOKEN"}, "403": {"INSUFFICIENT_ROLE"}, "404": {"USER_NOT_FOUND"}}
    if principal is not SessionUser:
        expected["401"].add("API_KEY_INVALID")
        expected["403"].add("API_KEY_USER_MISMATCH")
    for number, codes in expected.items():
        assert set(responses[number]["content"]["application/json"]["examples"]) == codes


def test_swagger_common_failures_match_endpoint_security(contract_app):
    """All public operations describe unexpected errors and their own credential failures."""
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    for path, methods in paths.items():
        for method, operation in methods.items():
            responses = operation["responses"]
            examples = responses["500"]["content"]["application/json"]["examples"]
            assert examples["INTERNAL_ERROR"]["value"]["error"] == "INTERNAL_ERROR", (method, path)
            schemes = {name for security in operation.get("security", []) for name in security}
            if "OAuth2PasswordBearer" in schemes:
                credentials = responses["401"]["content"]["application/json"]["examples"]
                assert "INVALID_TOKEN" in credentials, (method, path)
                assert ("API_KEY_INVALID" in credentials) == ("APIKeyHeader" in schemes), (
                    method,
                    path,
                )


@pytest.mark.parametrize(
    "event_type", ["api_key.created", "api_key.status_updated", "api_key.deleted"]
)
def test_sse_data_matches_typed_event_contract(event_type):
    """Scenario: API-key event frames carry the shared APIKeyResponse payload schema."""
    # Given: the public API-key fields used by the service publisher.
    event = build_realtime_event(
        event_type,
        {
            "api_key": {
                "id": 1,
                "name": "test",
                "key_prefix": "sk_live_test",
                "created_at": datetime.now(UTC).isoformat(),
                "request_count": 0,
            }
        },
    )
    # When: transport serializes the event into an SSE frame.
    frame = encode_sse_event(event)
    data = next(line[6:] for line in frame.splitlines() if line.startswith("data: "))
    # Then: the JSON data, not the whole stream, conforms to the event contract.
    parsed = RealtimeStreamEvent.model_validate_json(data).root
    assert parsed.type == event_type
    assert parsed.payload.api_key.id == 1
    assert json.loads(data)["id"] == event.id


def test_photo_errors_match_each_transport(contract_app):
    """Query failures and invalid uploads have different 422 envelopes."""
    photo = contract_app.openapi()["paths"]["/api/v1/auth/me/photo"]
    read = photo["get"]["responses"]
    upload = photo["put"]["responses"]
    delete = photo["delete"]["responses"]
    assert read["422"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/HTTPValidationError"
    )
    assert upload["422"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/AuthErrorResponse"
    )
    assert upload["413"]["description"] == "Content Too Large"
    assert upload["422"]["description"] == "Unprocessable Content"
    assert "413" not in read and "413" not in delete and "422" not in delete


def test_json_requests_reject_unknown_fields_and_document_patch(contract_app):
    """All JSON bodies, including optional refresh, use a closed request model."""
    spec = contract_app.openapi()
    schemas = spec["components"]["schemas"]
    for path, methods in spec["paths"].items():
        if path == "/api/v1/billing/webhook":
            # Provider-signed events are raw JSON, not an application request model.
            continue
        for operation in methods.values():
            content = operation.get("requestBody", {}).get("content", {})
            if "application/json" not in content:
                continue
            body = content["application/json"]["schema"]
            for variant in body.get("anyOf", [body]):
                if variant.get("type") != "null":
                    name = variant["$ref"].split("/")[-1]
                    assert schemas[name]["additionalProperties"] is False, name
    patch = schemas["UpdateProfileForm"]
    assert patch["minProperties"] == 1
    assert patch["properties"]["name"]["type"] == "string"
    assert "name" not in patch.get("required", [])
    assert "profile_image_url" not in patch["properties"]


def test_named_acknowledgements(contract_app):
    """The generated client can rely on the actual response field names."""
    paths = contract_app.openapi()["paths"]
    for path, model in (
        ("auth/logout", "MessageResponse"),
        ("auth/reset-password", "MessageResponse"),
        ("auth/forgot-password", "MessageResponse"),
        ("auth/resend-verification", "MessageResponse"),
        ("auth/me/password/code", "VerificationCodeResponse"),
        ("auth/me/deletion-code", "VerificationCodeResponse"),
        ("billing/webhook", "BillingWebhookResponse"),
    ):
        response = paths["/api/v1/" + path]["post"]["responses"]["200"]
        assert response["content"]["application/json"]["schema"]["$ref"].endswith("/" + model)


def test_workflow_and_nested_authentication_errors_are_documented(contract_app):
    client = TestClient(contract_app)
    assert "url: '/openapi.json'" in client.get("/docs").text
    assert client.get("/openapi.json").json() == contract_app.openapi()
    paths = client.get("/openapi.json").json()["paths"]

    def codes(path, method, status):
        response = paths["/api/v1/auth/" + path][method]["responses"][status]
        examples = response["content"]["application/json"]["examples"]
        assert all(entry["value"]["detail"]["error"] == key for key, entry in examples.items())
        return set(examples)

    assert codes("login", "post", "403") == {"LOGIN_DISABLED", "EMAIL_NOT_VERIFIED"}
    assert codes("me", "get", "401") == {"INVALID_TOKEN", "API_KEY_INVALID"}
    assert codes("me/password/code", "post", "401") == {"INVALID_TOKEN", "INVALID_CREDENTIALS"}
    assert "413" not in paths["/api/v1/auth/me/photo"]["get"]["responses"]
    assert "413" not in paths["/api/v1/auth/me/photo"]["delete"]["responses"]


def test_csrf_requires_both_cookies_and_bootstrap_header(contract_app):
    schema = contract_app.openapi()
    csrf = schema["paths"]["/api/v1/auth/csrf"]["get"]
    assert csrf["security"] == [{"RefreshTokenCookie": [], "RefreshSessionCookie": []}]
    schemes = schema["components"]["securitySchemes"]
    for key, name in (
        ("RefreshTokenCookie", "template_refresh_token"),
        ("RefreshSessionCookie", "template_refresh_sid"),
    ):
        assert schemes[key] == {"in": "cookie", "type": "apiKey", "name": name}
    (header,) = csrf["parameters"]
    assert header["in"] == "header" and header["name"] == "X-CSRF-Bootstrap"
    assert header["required"] and header["schema"]["enum"] == ["1"]


def test_billing_catalog_swagger_errors(contract_app):
    # Given/When: the two catalog endpoints have different failure paths.
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    settings = paths["/api/v1/billing/config"]["get"]["responses"]
    plans = paths["/api/v1/billing/plans"]["get"]["responses"]
    # Then: only the remote operation advertises provider failures.
    assert "502" not in settings and "503" not in settings
    assert set(plans["502"]["content"]["application/json"]["examples"]) == {"BILLING_UNAVAILABLE"}
    assert set(plans["503"]["content"]["application/json"]["examples"]) == {
        "BILLING_PLAN_UNAVAILABLE"
    }


def test_billing_account_swagger_errors(contract_app):
    # Given: a payment method change and a read-only method list.
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    methods = paths["/api/v1/billing/payment-methods"]
    change = paths["/api/v1/billing/payment-methods/{method_id}"]
    # Then: only changes can conflict with a subscription.
    assert "409" not in methods["get"]["responses"]
    assert set(change["post"]["responses"]["409"]["content"]["application/json"]["examples"]) == {
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_METHOD_REQUIRED",
    }


def test_subscription_conflicts_are_specific_to_the_operation(contract_app):
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]

    def conflicts(path):
        response = paths["/api/v1/billing/" + path]["post"]["responses"]["409"]
        return set(response["content"]["application/json"]["examples"])

    assert conflicts("checkout-sessions") == {
        "BILLING_CHECKOUT_CONFLICT",
        "BILLING_RECONCILIATION_REQUIRED",
    }
    assert conflicts("subscription/change") == {
        "BILLING_CHANGE_CONFLICT",
        "BILLING_RECONCILIATION_REQUIRED",
    }


def test_invoice_and_portal_swagger_errors(contract_app):
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    for path in ("invoices", "invoices/{invoice_id}"):
        responses = paths["/api/v1/billing/" + path]["get"]["responses"]
        assert "BILLING_NOT_FOUND" in responses["404"]["content"]["application/json"]["examples"]
        assert "409" not in responses
    portal = paths["/api/v1/billing/portal-sessions"]["post"]["responses"]
    assert set(portal["503"]["content"]["application/json"]["examples"]) == {
        "BILLING_DISABLED",
        "BILLING_PLAN_UNAVAILABLE",
    }


def test_webhook_swagger_errors_do_not_require_login(contract_app):
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    webhook = paths["/api/v1/billing/webhook"]["post"]
    (signature,) = webhook["parameters"]
    assert signature["in"] == "header" and signature["name"].lower() == "stripe-signature"
    assert signature["required"]
    body = webhook["requestBody"]
    assert body["required"] and "262144" in body["description"]
    assert body["content"]["application/json"]["schema"]["type"] == "object"
    responses = webhook["responses"]
    assert "401" not in responses
    assert set(responses["400"]["content"]["application/json"]["examples"]) == {
        "BILLING_WEBHOOK_INVALID"
    }
    assert (
        "BILLING_WEBHOOK_UNAVAILABLE" in responses["503"]["content"]["application/json"]["examples"]
    )


def test_admin_swagger_separates_protected_and_demo_errors(contract_app):
    paths = TestClient(contract_app).get("/openapi.json").json()["paths"]
    for path in ("status", "demo/users", "demo/status"):
        responses = paths["/api/v1/admin/" + path]["get"]["responses"]
        demo = path.startswith("demo/")
        assert ("401" in responses) == (not demo)
        error = "ADMIN_DEMO_FAILED" if demo else "ADMIN_STATUS_FAILED"
        assert set(responses["503"]["content"]["application/json"]["examples"]) == {error}
        if demo:
            assert (
                "ADMIN_DEMO_DISABLED" in responses["404"]["content"]["application/json"]["examples"]
            )


@pytest.fixture
def error_app():
    app = FastAPI()
    register_exception_handlers(app)
    return app


def test_same_error_code_preserves_specific_messages(error_app):
    """Scenario: two credential failures share a status and code but explain different causes."""
    from app.modules.auth.authorization.exceptions import CredentialsRequired
    from app.modules.auth.session.exceptions import InvalidAccessToken

    # Given: either failure can reach the same HTTP boundary.
    @error_app.get("/test/credentials")
    async def credentials(missing: bool):
        if missing:
            raise CredentialsRequired()
        raise InvalidAccessToken()

    # When: credentials are missing or malformed.
    client = TestClient(error_app)
    missing = client.get("/test/credentials?missing=true")
    invalid = client.get("/test/credentials?missing=false")

    # Then: the handler keeps the public messages and shared response shape.
    assert missing.status_code == invalid.status_code == 401
    assert missing.json()["detail"] == {
        "error": "INVALID_TOKEN",
        "message": "Bearer token or API key is required.",
    }
    assert invalid.json()["detail"] == {
        "error": "INVALID_TOKEN",
        "message": "Invalid bearer token.",
    }


def test_unknown_domain_error_is_sanitized(error_app):
    """Scenario: an unregistered domain failure cannot expose internal data."""
    from app.common.exceptions import DomainError

    # Given: a code without an HTTP contract.
    class UnmappedError(DomainError):
        code = "UNMAPPED"

    @error_app.get("/test/unmapped")
    async def unmapped():
        raise UnmappedError(reason="private")

    # When: the error reaches the shared domain handler.
    response = TestClient(error_app).get("/test/unmapped")

    # Then: only the standard server failure is exposed.
    assert response.status_code == 500
    assert response.json() == {
        "error": "INTERNAL_ERROR",
        "message": "An unexpected error occurred.",
    }


def test_login_declares_errors_on_fastapi_route(contract_app):
    route = next(route for route in contract_app.routes if route.path == "/api/v1/auth/login")
    assert type(route) is APIRoute
    examples = route.responses[401]["content"]["application/json"]["examples"]
    assert "INVALID_CREDENTIALS" in examples
