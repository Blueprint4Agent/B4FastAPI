from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.common.domain.email import Email
from app.config.runtime import application_config
from app.http.dependencies.authentication import (
    get_current_directory_user,
    get_current_session_user,
    get_current_user,
)
from app.http.exception_handlers import register_exception_handlers
from app.routers.common.responses import UserResponse
from app.routers.v1.auth import admin, login, me, oauth, session, signup
from app.routers.v1.router import auth_router
from tests.fixtures.api_contract_data import (
    AUTH_REFRESH_REQUEST_PAYLOAD,
)
from tests.fixtures.payload_data import (
    VALID_PASSWORD,
    build_login_payload,
    build_signup_payload,
)

pytestmark = pytest.mark.api_test


@pytest.fixture(autouse=True)
def account_actions(monkeypatch, sample_user):
    result = SimpleNamespace(
        user=sample_user,
        session_id="test-session",
        providers=(),
        access_token=f"access-token-for-{sample_user.id}",
        refresh_token="refresh-token-for-test",
        remember_me=False,
    )
    monkeypatch.setattr(signup.RegisterUser, "execute", AsyncMock(return_value=sample_user))
    monkeypatch.setattr(
        login.Login,
        "execute",
        AsyncMock(return_value=result),
    )
    monkeypatch.setattr(
        oauth.ListProviders,
        "execute",
        AsyncMock(return_value=SimpleNamespace(providers=("google",))),
    )
    monkeypatch.setattr(session.Logout, "execute", AsyncMock())
    monkeypatch.setattr(
        session.RefreshToken,
        "execute",
        AsyncMock(
            side_effect=lambda data: SimpleNamespace(
                session_id=data.session_id,
                access_token="rotated-access-token",
                refresh_token=data.refresh_token or "refresh-token-mock-value",
                remember_me=False,
            )
        ),
    )
    monkeypatch.setattr(me.UpdateProfile, "execute", AsyncMock())
    monkeypatch.setattr(
        admin.GetRoleStats,
        "execute",
        AsyncMock(
            return_value=SimpleNamespace(stats=dict(total_users=51, active_users=51, admin_users=1))
        ),
    )


def create_auth_test_client(user: UserResponse, with_user_auth: bool = False) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(auth_router, prefix="/api/v1")
    if with_user_auth:
        app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def create_auth_admin_test_client(admin_user: UserResponse) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(auth_router, prefix="/api/v1")
    app.dependency_overrides[get_current_directory_user] = lambda: admin_user
    return TestClient(app)


def test_signup_success(sample_user: UserResponse):
    """Scenario: signup route returns user payload on valid input."""
    client = create_auth_test_client(sample_user)

    # Given/When: valid signup payload is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload())

    # Then: route returns success contract.
    assert response.status_code == 200
    assert response.json()["email"] == "tester@example.com"
    assert signup.RegisterUser.execute.await_args.args[0].email == Email("tester@example.com")


def test_signup_rejects_invalid_fields_before_action(sample_user):
    """Scenario: request constraints run before application work and redact rejected values."""
    # Given: a malformed address, password and normalized nickname.
    client = create_auth_test_client(sample_user)
    payload = build_signup_payload(email="not-an-email", name="  a ", password="Secret!")
    # When: all three fields are invalid.
    response = client.post("/api/v1/auth/signup", json=payload)
    # Then: no submitted value or internal validation context is returned.
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert {item["loc"][-1] for item in errors} == {"email", "name", "password"}
    assert all(set(item) == {"type", "loc", "msg"} for item in errors)
    assert "Secret!" not in response.text and "not-an-email" not in response.text
    signup.RegisterUser.execute.assert_not_awaited()


def test_both_login_formats_share_email_type_and_safe_validation(sample_user):
    """Scenario: JSON and OAuth form requests have the same input contract."""
    # Given: valid and invalid credentials for both transports.
    client = create_auth_test_client(sample_user)
    for path, encoding, field in (("login", "json", "email"), ("token", "data", "username")):
        # When: short passwords and invalid emails are submitted.
        action = login.Login.execute
        action.reset_mock()
        request = {field: "no-domain", "password": "Bad123!"}
        response = client.post(f"/api/v1/auth/{path}", **{encoding: request})
        # Then: both requests stop before login and never echo credentials.
        assert response.status_code == 422
        assert {tuple(item["loc"]) for item in response.json()["detail"]} == {
            ("body", field),
            ("body", "password"),
        }
        assert "Bad123!" not in response.text
        action.assert_not_awaited()
        request = {field: sample_user.email, "password": VALID_PASSWORD}
        response = client.post(f"/api/v1/auth/{path}", **{encoding: request})
        assert response.status_code == 200
        if path == "token":
            assert "set-cookie" not in response.headers
        assert action.await_args.args[0].email == Email(sample_user.email)


@pytest.mark.parametrize(
    ("path", "operation"),
    [
        ("password/code", me.RequestPasswordChangeCode),
        ("deletion-code", me.RequestAccountDeletionCode),
    ],
)
def test_account_code_response_exposes_only_timing_fields(
    sample_user, monkeypatch, path, operation
):
    client = create_auth_test_client(sample_user)
    client.app.dependency_overrides[get_current_session_user] = lambda: sample_user
    result = SimpleNamespace(
        expires_in=300,
        retry_after=45,
        recipient=SimpleNamespace(
            user_id=sample_user.id, email=sample_user.email, name=sample_user.name
        ),
    )
    monkeypatch.setattr(operation, "execute", AsyncMock(return_value=result))

    response = client.post(f"/api/v1/auth/me/{path}")

    assert response.status_code == 200
    assert response.json() == {"expires_in": 300, "retry_after": 45}


def test_invalid_code_does_not_reach_password_change(sample_user, monkeypatch):
    """Scenario: format checks reject code and password before the use case."""
    # Given: a session-authenticated user.
    client = create_auth_test_client(sample_user)
    client.app.dependency_overrides[get_current_session_user] = lambda: sample_user
    action = AsyncMock()
    monkeypatch.setattr(me.ChangePassword, "execute", action)
    # When: neither field meets the request contract.
    response = client.post(
        "/api/v1/auth/me/password", json={"code": "9x8765", "password": "short!"}
    )
    # Then: neither secret is returned.
    assert response.status_code == 422
    assert "9x8765" not in response.text and "short!" not in response.text
    assert {item["loc"][-1] for item in response.json()["detail"]} == {"code", "password"}
    action.assert_not_awaited()


def test_signup_prefers_x_app_language_header(sample_user: UserResponse):
    """Scenario: signup passes X-App-Language header to the use case when both language headers exist."""
    client = create_auth_test_client(sample_user)
    response = client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(),
        headers={
            "X-App-Language": "ko",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    assert response.status_code == 200
    assert signup.RegisterUser.execute.await_args.args[0].language == "ko"


def test_oauth_providers_success(sample_user: UserResponse):
    """Scenario: oauth providers route returns configured provider list."""
    client = create_auth_test_client(sample_user)

    # When: provider list is requested.
    response = client.get("/api/v1/auth/oauth/providers")

    # Then: one provider from fake service is returned.
    assert response.status_code == 200
    assert response.json()["providers"][0]["provider"] == "google"


@pytest.mark.parametrize("trusted", [False, True])
def test_login_uses_http_client_info(sample_user, monkeypatch, trusted):
    """Scenario: login uses request metadata and respects the proxy trust setting."""
    monkeypatch.setattr(application_config, "TRUST_PROXY_HEADERS", trusted)
    client = create_auth_test_client(sample_user)
    response = client.post(
        "/api/v1/auth/login",
        json={
            **build_login_payload(email=sample_user.email),
            "ip": "untrusted",
            "user_agent": "fake",
        },
    )
    assert response.status_code == 422
    assert {error["loc"][-1] for error in response.json()["detail"]} == {"ip", "user_agent"}
    login.Login.execute.assert_not_awaited()
    response = client.post(
        "/api/v1/auth/login",
        json=build_login_payload(email=sample_user.email),
        headers={
            "User-Agent": "test-browser",
            "X-Forwarded-For": "192.0.2.1, 192.0.2.2",
            "X-Real-IP": "192.0.2.3",
        },
    )
    assert response.status_code == 200
    arguments = login.Login.execute.await_args.args[0]
    assert arguments.ip == ("192.0.2.1" if trusted else "testclient")
    assert arguments.user_agent == "test-browser"


def test_login_success_returns_token_contract(sample_user: UserResponse):
    """Scenario: login route returns token payload on valid input."""
    client = create_auth_test_client(sample_user)

    # Given/When: valid login payload is submitted.
    response = client.post(
        "/api/v1/auth/login",
        json=build_login_payload(email=sample_user.email, password=VALID_PASSWORD),
    )

    # Then: login contract includes bearer tokens and user.
    assert response.status_code == 200
    payload = response.json()
    assert "session_id" not in payload and "remember_me" not in payload
    assert payload["token_type"] == "bearer"
    assert payload["user"]["email"] == sample_user.email
    assert payload["access_token"]
    assert payload["refresh_token"]


@pytest.mark.parametrize("https", [False, True])
@pytest.mark.parametrize("remember_me", [False, True])
def test_login_cookie_contract(sample_user: UserResponse, https: bool, remember_me: bool):
    """Scenario: login cookie attributes follow transport security and persistence choices."""
    # Given: the router and a fake auth service, without external dependencies.
    client = create_auth_test_client(sample_user)
    # Deliberately disagree with the form to catch a second policy decision in HTTP.
    login.Login.execute.return_value.remember_me = remember_me
    response = client.post(
        "/api/v1/auth/login",
        json=build_login_payload(email=sample_user.email, remember_me=not remember_me),
        headers={"X-Forwarded-Proto": "https"} if https else {},
    )
    # Then: input reaches the use case and both cookies follow its output.
    assert login.Login.execute.await_args.args[0].remember_me is not remember_me
    assert response.status_code == 200
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    assert {cookie.split("=", 1)[0] for cookie in cookies} == {
        "template_refresh_token",
        "template_refresh_sid",
    }
    for cookie in cookies:
        assert "HttpOnly" in cookie
        assert "Path=/" in cookie
        assert ("Secure" in cookie) is https
        assert ("SameSite=none" if https else "SameSite=lax") in cookie
        assert ("Max-Age=" in cookie) is remember_me


def test_oauth_provider_error_redirect_skips_refresh_cookies(sample_user, monkeypatch):
    client = create_auth_test_client(sample_user)
    monkeypatch.setattr(oauth, "failure_destination", lambda: "/failure")
    response = client.get(
        "/api/v1/auth/oauth/google/callback?error=access_denied", follow_redirects=False
    )
    assert response.status_code == 307
    assert response.headers["location"] == "/failure?error=access_denied"
    assert "set-cookie" not in response.headers


def test_refresh_success_returns_token_contract(sample_user: UserResponse):
    """Scenario: refresh route returns an access token and the retained refresh token."""
    client = create_auth_test_client(sample_user)

    # Given/When: refresh request payload is submitted.
    response = client.post("/api/v1/auth/refresh", json=AUTH_REFRESH_REQUEST_PAYLOAD)

    # Then: refresh contract retains the refresh token supplied to the service.
    assert response.status_code == 200
    payload = response.json()
    assert "session_id" not in payload and "remember_me" not in payload
    assert payload["token_type"] == "bearer"
    assert response.headers["cache-control"] == "no-store"
    assert response.cookies["template_refresh_sid"] == AUTH_REFRESH_REQUEST_PAYLOAD["session_id"]
    assert response.cookies["template_refresh_token"] == payload["refresh_token"]
    assert payload["access_token"] == "rotated-access-token"
    assert payload["refresh_token"] == AUTH_REFRESH_REQUEST_PAYLOAD["refresh_token"]


def test_me_requires_authentication(sample_user: UserResponse):
    """Scenario: protected route denies access without auth dependency."""
    client = create_auth_test_client(sample_user)

    # When: /me is requested without overriding get_current_user.
    response = client.get("/api/v1/auth/me")

    # Then: auth guard returns invalid token error.
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "INVALID_TOKEN"


def test_me_success_with_dependency_override(sample_user: UserResponse):
    """Scenario: protected route returns current user when auth is injected."""
    client = create_auth_test_client(sample_user, with_user_auth=True)

    # When: /me is requested with auth dependency override.
    response = client.get("/api/v1/auth/me")

    # Then: current user payload is returned.
    assert response.status_code == 200
    assert response.json()["id"] == sample_user.id


def test_logout_success_with_dependency_override(sample_user: UserResponse):
    """Scenario: logout route succeeds when current user dependency is provided."""
    client = create_auth_test_client(sample_user, with_user_auth=True)

    # When: logout is requested with dependency-injected current user.
    response = client.post("/api/v1/auth/logout")

    # Then: logout success message is returned.
    assert response.status_code == 200
    assert response.json()["message"] == "Successfully logged out."
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    assert all("Max-Age=0" in cookie for cookie in cookies)
    assert "cache-control" not in response.headers


def test_admin_user_role_stats_success(sample_admin_user: UserResponse):
    """Scenario: admin-only stats route returns aggregated role metrics for admin user."""
    client = create_auth_admin_test_client(sample_admin_user)

    # When: admin role requests role stats endpoint.
    response = client.get("/api/v1/auth/admin/user-role-stats")

    # Then: role stats payload is returned.
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_users"] == 51
    assert payload["admin_users"] == 1


def test_admin_user_role_stats_requires_admin_role(sample_user: UserResponse):
    """Scenario: admin-only stats route rejects non-admin role with domain permission error."""
    client = create_auth_test_client(sample_user, with_user_auth=True)

    # When: non-admin user requests admin stats endpoint.
    response = client.get("/api/v1/auth/admin/user-role-stats")

    # Then: insufficient-role domain error is returned.
    assert response.status_code == 403
    assert response.json()["detail"]["error"] == "INSUFFICIENT_ROLE"


def test_keyboard_shortcuts_reject_anonymous_updates(sample_user):
    """The PATCH route keeps its authentication boundary with a valid payload."""
    client = create_auth_test_client(sample_user)
    response = client.patch(
        "/api/v1/auth/me",
        json={
            "keyboard_shortcuts": {
                "toggleSidebar": ["b"],
                "openSettings": ["mod", ","],
                "openProfile": ["mod", "shift", "p"],
            }
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "INVALID_TOKEN"


def test_csrf_response_maps_the_internal_token_to_the_public_field():
    output = SimpleNamespace(token="test-proof", session_id="private")
    response = session.CsrfTokenResponse.model_validate(output)
    assert response.model_dump(by_alias=True) == {"csrf_token": "test-proof"}
    assert "test-proof" not in repr(response)


def test_login_contract_reads_nested_attributes_and_excludes_private_fields(sample_user):
    from app.routers.v1.auth.login import LoginResponse

    user = SimpleNamespace(**sample_user.model_dump(), password_hash="private", password="private")
    result = SimpleNamespace(
        user=user, access_token="access", refresh_token="refresh", session_id="private"
    )
    data = LoginResponse.model_validate(result).model_dump()
    assert data["user"] == sample_user.model_dump()
    assert set(data) == {"user", "access_token", "refresh_token", "token_type"}


def test_input_normalization_precedes_length_checks():
    """Scenario: whitespace handling stays specific to the requesting workflow."""
    from pydantic import ValidationError

    from app.routers.v1.billing.account import BillingProfileForm
    from tests.fixtures.billing_data import SETUP_REQUEST

    # Given: padded fields and an address with intentional uppercase letters.
    email = "  Person@Example.com "
    name = "  " + "가" * 50 + "  "
    # When: billing accepts trimmed addresses and registration preserves account identifiers.
    billing = BillingProfileForm(
        **SETUP_REQUEST, email=email, name="Test", address={"country": " KR "}
    )
    form = signup.SignupForm(email=email.strip(), name=name, password=VALID_PASSWORD)
    with pytest.raises(ValidationError):
        signup.SignupForm(email=email, name=name, password=VALID_PASSWORD)
    # Then: the model contains an Email, but its wire representation stays a string.
    assert billing.email == form.email == Email(email.strip())
    assert billing.address.country == "KR"
    assert form.model_dump()["email"] == email.strip()
    assert form.name == name.strip()


@pytest.mark.parametrize(
    "body", [{}, {"name": None}, {"bio": "ok", "nmae": "typo"}, {"profile_image_url": None}]
)
def test_profile_patch_rejects_invalid_changes_before_execution(sample_user, body):
    client = create_auth_test_client(sample_user, with_user_auth=True)
    response = client.patch("/api/v1/auth/me", json=body)
    assert response.status_code == 422
    me.UpdateProfile.execute.assert_not_awaited()


def test_profile_patch_preserves_explicit_clear_and_omits_absent_name(sample_user):
    client = create_auth_test_client(sample_user, with_user_auth=True)
    me.UpdateProfile.execute.return_value = sample_user
    response = client.patch("/api/v1/auth/me", json={"bio": None})
    assert response.status_code == 200
    assert me.UpdateProfile.execute.await_args.args[0].changes == {"bio": None}


def test_photo_query_validation_matches_documented_422(sample_user):
    client = create_auth_test_client(sample_user, with_user_auth=True)
    response = client.get("/api/v1/auth/me/photo", params={"version": "x" * 33})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "version"]


def test_unknown_json_fields_do_not_reach_authentication(sample_user):
    client = create_auth_test_client(sample_user)
    for action, payload in (
        ("signup", {**build_signup_payload(), "role": "admin"}),
        ("refresh", {"unexpected": "private-value"}),
    ):
        response = client.post("/api/v1/auth/" + action, json=payload)
        assert response.status_code == 422
        assert response.json()["detail"][0]["type"] == "extra_forbidden"
        assert "private-value" not in response.text
    signup.RegisterUser.execute.assert_not_awaited()
    session.RefreshToken.execute.assert_not_awaited()
