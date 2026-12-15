from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config.runtime import application_config
from app.http.dependencies.authentication import get_current_directory_user, get_current_user
from app.main import ACCOUNT_ROUTERS, register_exception_handlers
from app.routers.common.responses import UserResponse
from app.routers.v1 import my_account, oauth, registration, session, sign_in, user_directory
from tests.fixtures.api_contract_data import (
    AUTH_PASSWORD_POLICY_CASES,
    AUTH_REFRESH_REQUEST_PAYLOAD,
)
from tests.fixtures.payload_data import (
    INVALID_EMAIL,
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
    )
    monkeypatch.setattr(registration, "signup_action", AsyncMock(return_value=sample_user))
    monkeypatch.setattr(
        sign_in,
        "login_action",
        AsyncMock(return_value=result),
    )
    monkeypatch.setattr(
        oauth,
        "providers_action",
        lambda: ("google",),
    )
    monkeypatch.setattr(session, "logout_action", AsyncMock())
    monkeypatch.setattr(
        session,
        "refresh",
        AsyncMock(
            side_effect=lambda *, session_id, refresh_token, **_: SimpleNamespace(
                session_id=session_id,
                access_token="rotated-access-token",
                refresh_token=refresh_token or "refresh-token-mock-value",
                remember_me=False,
            )
        ),
    )
    monkeypatch.setattr(my_account, "update_profile", AsyncMock())
    monkeypatch.setattr(
        user_directory,
        "role_stats",
        AsyncMock(return_value=dict(total_users=51, active_users=51, admin_users=1)),
    )


def create_auth_test_client(user: UserResponse, with_user_auth: bool = False) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    for router in ACCOUNT_ROUTERS:
        app.include_router(router, prefix="/api/v1/auth")
    if with_user_auth:
        app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def create_auth_admin_test_client(admin_user: UserResponse) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    for router in ACCOUNT_ROUTERS:
        app.include_router(router, prefix="/api/v1/auth")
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
    assert registration.signup_action.await_args.kwargs["language"] == "ko"


def test_signup_validation_error_returns_422(sample_user: UserResponse):
    """Scenario: signup rejects password that violates schema constraints."""
    client = create_auth_test_client(sample_user)

    # Given/When: weak password is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(password="weakpass"))

    # Then: request validation fails before service logic.
    assert response.status_code == 422


def test_signup_invalid_email_format_returns_422(sample_user: UserResponse):
    """Scenario: signup rejects invalid email format."""
    client = create_auth_test_client(sample_user)

    # Given/When: malformed email is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(email=INVALID_EMAIL))

    # Then: request validation fails.
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("password", "expected_fragment"),
    AUTH_PASSWORD_POLICY_CASES,
)
def test_signup_password_policy_validation_returns_422(
    sample_user: UserResponse, password: str, expected_fragment: str
):
    """Scenario: signup enforces password policy branches."""
    client = create_auth_test_client(sample_user)

    # Given/When: policy-violating password is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(password=password))

    # Then: request is rejected with validation context.
    assert response.status_code == 422
    assert expected_fragment in str(response.json()).lower()


def test_login_invalid_email_format_returns_422(sample_user: UserResponse):
    """Scenario: login rejects malformed email payload."""
    client = create_auth_test_client(sample_user)

    # Given/When: login is attempted with malformed email.
    response = client.post("/api/v1/auth/login", json=build_login_payload(email=INVALID_EMAIL))

    # Then: request validation fails.
    assert response.status_code == 422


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
        headers={
            "User-Agent": "test-browser",
            "X-Forwarded-For": "192.0.2.1, 192.0.2.2",
            "X-Real-IP": "192.0.2.3",
        },
    )
    assert response.status_code == 200
    arguments = sign_in.login_action.await_args.kwargs
    assert arguments["ip"] == ("192.0.2.1" if trusted else "testclient")
    assert arguments["user_agent"] == "test-browser"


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
    # When: login requests session or persistent cookies over HTTP or forwarded HTTPS.
    response = client.post(
        "/api/v1/auth/login",
        json=build_login_payload(email=sample_user.email, remember_me=remember_me),
        headers={"X-Forwarded-Proto": "https"} if https else {},
    )
    # Then: both cookies match the published transport contract.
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


@pytest.mark.parametrize(
    "keys",
    [
        {"toggleSidebar": [], "openSettings": ["b"]},
        {"toggleSidebar": ["shift"], "openSettings": ["b"]},
        {"toggleSidebar": ["b"], "openSettings": ["b"]},
        {"toggleSidebar": ["b"], "openSettings": [","], "openProfile": ["b"]},
        {"toggleSidebar": ["b"], "openSettings": ["mod", "p"], "openProfile": ["ctrl", "p"]},
        {"toggleSidebar": ["mod", "b"], "openSettings": ["ctrl", "b"]},
        {"toggleSidebar": ["mod", "ctrl", "b"], "openSettings": [","]},
        {"toggleSidebar": ["b"]},
        {"toggleSidebar": ["b"], "openSettings": [","], "other": ["x"]},
        {"toggleSidebar": ["x" * 33], "openSettings": [","]},
    ],
)
def test_keyboard_shortcut_validation_stops_before_use_case(sample_user, keys):
    """All invalid maps fail at the real router/schema boundary without a database."""
    client = create_auth_test_client(sample_user, with_user_auth=True)
    response = client.patch("/api/v1/auth/me", json={"keyboard_shortcuts": keys})
    assert response.status_code == 422
    assert response.json()["detail"]
    my_account.update_profile.assert_not_awaited()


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


def test_login_contract_reads_nested_attributes_and_excludes_private_fields(sample_user):
    from app.routers.v1.sign_in import LoginResponse

    user = SimpleNamespace(**sample_user.model_dump(), password_hash="private", password="private")
    result = SimpleNamespace(
        user=user, access_token="access", refresh_token="refresh", session_id="private"
    )
    data = LoginResponse.model_validate(result, from_attributes=True).model_dump()
    assert data["user"] == sample_user.model_dump()
    assert set(data) == {"user", "access_token", "refresh_token", "token_type"}
