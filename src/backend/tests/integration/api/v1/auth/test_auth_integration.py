import asyncio
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.infrastructure.database.provider as database
from app.config.runtime import mail_config
from app.modules.user.common.infrastructure.schema import User
from tests.fixtures.account import request_delete_code
from tests.fixtures.api_contract_data import AUTH_PASSWORD_POLICY_CASES
from tests.fixtures.payload_data import (
    INVALID_EMAIL,
    VALID_PASSWORD,
    build_login_payload,
    build_signup_payload,
)


async def _set_user_role_by_email(email: str, role: str) -> None:
    session_factory = database.get_session_factory()
    async with session_factory() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            raise AssertionError(f"Expected user for role update was not found: {email}")
        user.role = role
        await session.commit()


@pytest.mark.primary_data
def test_signup_validation_error_returns_422(integration_client: TestClient):
    """Scenario: signup rejects password that violates credential policy."""
    client = integration_client

    # Given/When: weak password is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(password="weakpass"))

    # Then: request validation fails in the credential module.
    assert response.status_code == 422


@pytest.mark.primary_data
def test_signup_invalid_email_format_returns_422(integration_client: TestClient):
    """Scenario: signup rejects invalid email format."""
    client = integration_client

    # Given/When: malformed email is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(email=INVALID_EMAIL))

    # Then: request validation fails.
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("password", "expected_fragment"),
    AUTH_PASSWORD_POLICY_CASES,
)
@pytest.mark.primary_data
def test_signup_password_policy_validation_returns_422(
    integration_client: TestClient, password: str, expected_fragment: str
):
    """Scenario: signup enforces password policy branches."""
    client = integration_client

    # Given/When: policy-violating password is submitted.
    response = client.post("/api/v1/auth/signup", json=build_signup_payload(password=password))

    # Then: request is rejected with validation context.
    assert response.status_code == 422
    assert expected_fragment in str(response.json()).lower()
    assert response.json()["detail"][0]["loc"] == ["body", "password"]
    assert password not in response.text


@pytest.mark.primary_data
def test_login_invalid_email_format_returns_422(integration_client: TestClient):
    """Scenario: login rejects malformed email payload."""
    client = integration_client

    # Given/When: login is attempted with malformed email.
    response = client.post("/api/v1/auth/login", json=build_login_payload(email=INVALID_EMAIL))

    # Then: request validation fails.
    assert response.status_code == 422


@pytest.mark.primary_data
def test_signup_and_login_flow(integration_client: TestClient):
    """Scenario: a new user can signup and login through real service+DB flow."""
    # Given: clean integration database from fixture.
    # When: user signs up with a valid payload.
    signup_response = integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="integration-user@example.com",
            name="Integration User",
            password=VALID_PASSWORD,
        ),
    )
    # Then: signup succeeds with user payload.
    assert signup_response.status_code == 200
    assert signup_response.json()["email"] == "integration-user@example.com"

    # When: same user logs in with valid credentials.
    login_response = integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="integration-user@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )
    # Then: token contract is returned.
    assert login_response.status_code == 200
    payload = login_response.json()
    assert payload["token_type"] == "bearer"
    assert payload["user"]["email"] == "integration-user@example.com"
    assert payload["access_token"]


@pytest.mark.primary_data
@pytest.mark.parametrize("remember_me", [False, True])
def test_cookie_refresh_preserves_refresh_token_and_logout_invalidates_session(
    integration_client: TestClient,
    remember_me: bool,
):
    """Scenario: browser cookie refresh retains its token and logout invalidates refresh access."""
    # Given: a registered user logs in through the real service and cookie transport.
    integration_client.post("/api/v1/auth/signup", json=build_signup_payload())
    login = integration_client.post(
        "/api/v1/auth/login", json=build_login_payload(remember_me=remember_me)
    )
    assert login.status_code == 200
    token = login.json()["refresh_token"]
    sid = integration_client.cookies["template_refresh_sid"]
    # When: an empty browser refresh request uses cookies instead of explicit token fields.
    csrf = integration_client.get("/api/v1/auth/csrf", headers={"X-CSRF-Bootstrap": "1"})
    assert csrf.status_code == 200
    assert csrf.headers["cache-control"] == "no-store"
    refreshed = integration_client.post(
        "/api/v1/auth/refresh", json={}, headers={"X-CSRF-Token": csrf.json()["csrf_token"]}
    )
    # Then: the existing refresh value/SID are retained, and logout invalidates them.
    assert refreshed.status_code == 200
    for response in (login, refreshed):
        cookies = response.headers.get_list("set-cookie")
        assert len(cookies) == 2
        assert all(("Max-Age=" in cookie) is remember_me for cookie in cookies)
    assert refreshed.json()["refresh_token"] == token
    assert integration_client.cookies["template_refresh_sid"] == sid
    logout = integration_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
    )
    assert logout.status_code == 200
    assert "template_refresh_token" not in integration_client.cookies
    assert "template_refresh_sid" not in integration_client.cookies
    rejected = integration_client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": token,
            "session_id": sid,
            "user_id": login.json()["user"]["id"],
        },
    )
    assert rejected.status_code == 401
    assert "set-cookie" not in rejected.headers
    assert rejected.json()["detail"]["error"] == "INVALID_TOKEN"


@pytest.mark.primary_data
def test_me_with_bearer_token(integration_client: TestClient):
    """Scenario: /me returns current user when bearer token is valid."""
    # Given: a signed-up user.
    integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="me-user@example.com",
            name="Me User",
            password=VALID_PASSWORD,
        ),
    )
    # When: user logs in and gets an access token.
    login_response = integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="me-user@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )
    access_token = login_response.json()["access_token"]

    # And: token is used on protected /me.
    me_response = integration_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    # Then: user profile is returned.
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "me-user@example.com"


@pytest.mark.primary_data
def test_signup_duplicate_email_returns_409(integration_client: TestClient):
    """Scenario: signup returns domain conflict error for duplicate email."""
    payload = build_signup_payload(
        email="duplicate-user@example.com",
        name="Duplicate User",
        password=VALID_PASSWORD,
    )

    # Given: first signup is successful.
    first_response = integration_client.post("/api/v1/auth/signup", json=payload)
    assert first_response.status_code == 200

    # When: same email signs up again.
    second_response = integration_client.post("/api/v1/auth/signup", json=payload)
    # Then: auth domain error is returned.
    assert second_response.status_code == 409
    assert second_response.json()["detail"]["error"] == "EMAIL_ALREADY_EXISTS"


@pytest.mark.primary_data
def test_login_invalid_password_returns_401(integration_client: TestClient):
    """Scenario: login returns invalid credentials for wrong password."""
    # Given: existing user in DB.
    integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="wrong-pass@example.com",
            name="Wrong Pass User",
            password=VALID_PASSWORD,
        ),
    )

    # When: login is attempted with wrong password.
    login_response = integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="wrong-pass@example.com",
            password="InvalidPass1!",
            remember_me=False,
        ),
    )

    # Then: auth domain error is returned.
    assert login_response.status_code == 401
    assert login_response.json()["detail"]["error"] == "INVALID_CREDENTIALS"


@pytest.mark.primary_data
def test_admin_stats_forbidden_for_non_admin(integration_client: TestClient):
    """Scenario: admin-only stats endpoint rejects authenticated non-admin users."""
    # Given: regular user is created and logged in.
    integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="rbac-user@example.com",
            name="RBAC User",
            password=VALID_PASSWORD,
        ),
    )
    login_response = integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="rbac-user@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )
    access_token = login_response.json()["access_token"]

    # When: non-admin user requests admin stats.
    admin_stats_response = integration_client.get(
        "/api/v1/auth/admin/user-role-stats",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    # Then: permission error is returned.
    assert admin_stats_response.status_code == 403
    assert admin_stats_response.json()["detail"]["error"] == "INSUFFICIENT_ROLE"


@pytest.mark.primary_data
def test_admin_stats_success_for_admin(integration_client: TestClient):
    """Scenario: promoted admin user can access admin role stats endpoint."""
    # Given: user is created then promoted to admin role at DB layer.
    integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="rbac-admin@example.com",
            name="RBAC Admin",
            password=VALID_PASSWORD,
        ),
    )
    asyncio.run(_set_user_role_by_email("rbac-admin@example.com", "admin"))

    login_response = integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="rbac-admin@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )
    access_token = login_response.json()["access_token"]

    # When: admin user requests role stats.
    admin_stats_response = integration_client.get(
        "/api/v1/auth/admin/user-role-stats",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    # Then: stats payload is returned with at least one admin account.
    assert admin_stats_response.status_code == 200
    stats_payload = admin_stats_response.json()
    assert stats_payload["total_users"] >= 1
    assert stats_payload["admin_users"] >= 1


@pytest.mark.primary_data
@pytest.mark.email_enabled
def test_invalid_account_email_never_queues_mail(email_enabled_integration_client):
    """Scenario: malformed addresses fail before recovery or verification sends mail."""
    # Given: both workflows are enabled.
    client = email_enabled_integration_client
    sent = len(client.published_mail)
    # When: an invalid address is submitted for each workflow.
    for endpoint in ("forgot-password", "resend-verification"):
        response = client.post(f"/api/v1/auth/{endpoint}", json={"email": INVALID_EMAIL})
        # Then: the address is rejected and no message is queued.
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["body", "email"]
        assert len(client.published_mail) == sent


@pytest.mark.primary_data
@pytest.mark.email_enabled
def test_email_enabled_signup_requires_verification_before_login(
    email_enabled_integration_client: TestClient,
):
    """Scenario: use the actual queued verification link to unlock login."""
    # Given: signup succeeds while email verification is required.
    signup_response = email_enabled_integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="verify-required@example.com",
            name="Verify Required",
            password=VALID_PASSWORD,
        ),
        headers={"X-App-Language": "ko"},
    )
    assert signup_response.status_code == 200
    name, payload = email_enabled_integration_client.published_mail[-1]
    assert name == "b4fastapi.mail.send"
    assert payload["message"]["kind"] == "signup_verification"
    assert payload["message"]["language"] == "ko"
    link = urlsplit(payload["message"]["link"])
    assert link.path.endswith("/verify-email")
    (verification_token,) = parse_qs(link.query)["token"]

    # When: user attempts login before verification.
    blocked_login_response = email_enabled_integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="verify-required@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )

    # Then: login is rejected with EMAIL_NOT_VERIFIED.
    assert blocked_login_response.status_code == 403
    assert blocked_login_response.json()["detail"]["error"] == "EMAIL_NOT_VERIFIED"

    # When: verification token is consumed via verify-email endpoint.
    verify_response = email_enabled_integration_client.post(
        "/api/v1/auth/verify-email",
        json={"token": verification_token},
    )
    assert verify_response.status_code == 200

    # Then: login succeeds after verification.
    login_after_verify_response = email_enabled_integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="verify-required@example.com",
            password=VALID_PASSWORD,
            remember_me=False,
        ),
    )
    assert login_after_verify_response.status_code == 200
    assert login_after_verify_response.json()["user"]["email"] == "verify-required@example.com"


@pytest.mark.primary_data
@pytest.mark.email_enabled
def test_email_enabled_forgot_password_issues_reset_token(
    email_enabled_integration_client: TestClient,
):
    """The reset link delivered by mail can be consumed."""

    # Given: a signed-up user in email-enabled mode.
    signup_response = email_enabled_integration_client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(
            email="reset-enabled@example.com",
            name="Reset Enabled",
            password=VALID_PASSWORD,
        ),
        headers={"X-App-Language": "en"},
    )
    assert signup_response.status_code == 200

    # When: forgot-password endpoint is requested.
    forgot_password_response = email_enabled_integration_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "reset-enabled@example.com"},
        headers={"X-App-Language": "ko"},
    )

    # Then: endpoint returns accepted contract and issued token can be consumed.
    assert forgot_password_response.status_code == 200
    name, payload = email_enabled_integration_client.published_mail[-1]
    assert name == "b4fastapi.mail.send"
    assert payload["message"]["kind"] == "password_reset"
    assert payload["message"]["language"] == "ko"
    reset_token = parse_qs(urlsplit(payload["message"]["link"]).query)["token"][0]
    rejected = email_enabled_integration_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "password": "weakpass"},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"][0]["loc"] == ["body", "password"]
    assert reset_token not in rejected.text
    reset_password_response = email_enabled_integration_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "password": "NewValidPass1!"},
    )
    assert reset_password_response.status_code == 200

    # And: user can login with rotated password (still blocked until verify-email).
    login_after_reset_response = email_enabled_integration_client.post(
        "/api/v1/auth/login",
        json=build_login_payload(
            email="reset-enabled@example.com",
            password="NewValidPass1!",
            remember_me=False,
        ),
    )
    assert login_after_reset_response.status_code == 403
    assert login_after_reset_response.json()["detail"]["error"] == "EMAIL_NOT_VERIFIED"


@pytest.mark.primary_data
@pytest.mark.usefixtures("isolated_account_codes")
def test_delete_account_revokes_credentials_and_allows_fresh_signup(
    integration_client, monkeypatch
):
    """Scenario: confirmed deletion removes owned data and old tokens cannot access a replacement."""
    # Given: an account with a session and an owned API key.
    client = integration_client
    signup = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()
    login = client.post("/api/v1/auth/login", json=build_login_payload()).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    key = client.post("/api/v1/api-keys", json={"name": "delete-account-key"}, headers=headers)
    assert key.status_code == 200
    code = request_delete_code(client, headers, monkeypatch)
    api_headers = {"X-API-Key": key.json()["api_key"]}
    assert client.post("/api/v1/auth/me/deletion-code", headers=api_headers).status_code == 401
    assert (
        client.request(
            "DELETE",
            "/api/v1/auth/me",
            json={"email": signup["email"], "code": code},
            headers=api_headers,
        ).status_code
        == 401
    )
    wrong = "000000" if code != "000000" else "111111"
    assert (
        client.request(
            "DELETE",
            "/api/v1/auth/me",
            json={"email": signup["email"], "code": wrong},
            headers=headers,
        ).status_code
        == 400
    )
    # When: only a session plus matching email may delete the account.
    anonymous = client.request("DELETE", "/api/v1/auth/me", json={"email": signup["email"]})
    assert anonymous.status_code == 401
    malformed = client.request("DELETE", "/api/v1/auth/me", json={"email": "bad"}, headers=headers)
    assert malformed.status_code == 422
    mismatch = client.request(
        "DELETE",
        "/api/v1/auth/me",
        json={"email": "other@example.com", "code": code},
        headers=headers,
    )
    assert mismatch.status_code == 400
    assert "set-cookie" not in mismatch.headers
    assert client.cookies["template_refresh_token"] == login["refresh_token"]
    response = client.request(
        "DELETE", "/api/v1/auth/me", json={"email": signup["email"], "code": code}, headers=headers
    )
    assert response.status_code == 204
    assert response.content == b""
    assert len(response.headers.get_list("set-cookie")) == 2
    assert "template_refresh_sid" not in client.cookies
    assert "template_refresh_token" not in client.cookies
    assert client.post("/api/v1/auth/refresh", json={}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=api_headers).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 404
    assert client.post("/api/v1/auth/login", json=build_login_payload()).status_code == 401
    # Then: the email is reusable, but the old bearer subject is never reused (including SQLite).

    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
    replacement = client.post("/api/v1/auth/signup", json=build_signup_payload())
    assert replacement.status_code == 200
    assert replacement.json()["id"] != signup["id"]
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 404

    async def owned_counts():
        from sqlalchemy import func

        from app.modules.api_key.infrastructure.schema import APIKey
        from app.modules.auth.credential.infrastructure.schema import Credential
        from app.modules.auth.identity.infrastructure.schema import AuthIdentity

        async with database.get_db() as db:
            return [
                await db.scalar(
                    select(func.count()).select_from(model).where(model.user_id == signup["id"])
                )
                for model in (Credential, AuthIdentity, APIKey)
            ]

    assert asyncio.run(owned_counts()) == [0, 0, 0]


@pytest.mark.primary_data
@pytest.mark.usefixtures("isolated_account_codes")
def test_delete_last_admin_is_rejected(integration_client, monkeypatch):
    """Scenario: deleting the last active administrator preserves administrative access."""
    # Given: the only administrator.
    client = integration_client
    signup = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()
    asyncio.run(_set_user_role_by_email(signup["email"], "admin"))
    login = client.post("/api/v1/auth/login", json=build_login_payload()).json()
    code = request_delete_code(
        client, {"Authorization": f"Bearer {login['access_token']}"}, monkeypatch
    )
    # When: they confirm self deletion.
    response = client.request(
        "DELETE",
        "/api/v1/auth/me",
        json={"email": signup["email"], "code": code},
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    # Then: the account remains usable and the reason is actionable.
    assert response.status_code == 409
    assert response.json()["detail"]["error"] == "LAST_ADMIN_REQUIRED"


@pytest.mark.email_enabled
def test_welcome_is_queued_once_after_activation(email_enabled_integration_client):
    """Scenario: activation queues a localized greeting, while token replay does not."""
    from urllib.parse import parse_qs, urlparse

    # Given: a pending signup and its queued verification URL.
    client = email_enabled_integration_client
    client.post("/api/v1/auth/signup", json=build_signup_payload())
    message = client.published_mail[0][1]["message"]
    assert message["kind"] == "signup_verification"
    token = parse_qs(urlparse(message["link"]).query)["token"][0]
    # When: activation succeeds.
    response = client.post(
        "/api/v1/auth/verify-email", json={"token": token}, headers={"X-App-Language": "ko"}
    )
    # Then: one greeting is queued, with no new verification or password-reset task.
    assert response.status_code == 200
    assert [item[1]["message"]["kind"] for item in client.published_mail] == [
        "signup_verification",
        "welcome",
    ]
    assert client.published_mail[-1][1]["message"]["language"] == "ko"
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 401
    assert len(client.published_mail) == 2
