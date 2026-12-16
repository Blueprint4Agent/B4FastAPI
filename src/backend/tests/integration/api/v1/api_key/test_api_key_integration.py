import asyncio
import hashlib
import hmac
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config.runtime import session_config
from app.infrastructure.database.provider import get_db
from app.modules.api_key.infrastructure.schema import APIKey
from app.modules.user.common.infrastructure.schema import User
from app.usecases.request_access.authenticate_api_key import api_key
from tests.fixtures.api_contract_data import API_KEY_CREATE_PAYLOAD
from tests.fixtures.payload_data import (
    VALID_PASSWORD,
    build_login_payload,
    build_signup_payload,
)

pytestmark = pytest.mark.primary_data


def _signup_and_login(client: TestClient, email: str, password: str) -> dict:
    """Create an integration user and return login token payload."""
    # Given/When: a user signs up.
    signup_response = client.post(
        "/api/v1/auth/signup",
        json=build_signup_payload(email=email, name="Integration User", password=password),
    )
    # Then: signup succeeds.
    assert signup_response.status_code == 200

    # When: the same user logs in.
    login_response = client.post(
        "/api/v1/auth/login",
        json=build_login_payload(email=email, password=password, remember_me=False),
    )
    # Then: login succeeds and returns token payload.
    assert login_response.status_code == 200
    return login_response.json()


def test_api_key_name_validation(integration_client: TestClient):
    """Scenario: invalid names are rejected before write and stored names are trimmed."""
    # Given: an authenticated owner.
    login = _signup_and_login(integration_client, "key-name@example.com", VALID_PASSWORD)
    headers = {"Authorization": "Bearer " + login["access_token"]}
    path = "/api/v1/api-keys"
    # When: blank or oversized names are sent.
    for name in ("   ", "a" * 101):
        result = integration_client.post(path, headers=headers, json={"name": name})
        assert result.status_code == 422
        assert result.json()["detail"][0]["loc"] == ["body", "name"]
    # Then: only the normalized valid label is persisted.
    created = integration_client.post(path, headers=headers, json={"name": "  CI / QA #1  "})
    assert created.json()["key"]["name"] == "CI / QA #1"
    items = integration_client.get(path, headers=headers).json()["items"]
    assert [item["name"] for item in items] == ["CI / QA #1"]


def test_api_key_create_and_list_flow(integration_client: TestClient):
    """Scenario: authenticated user can create and list API keys."""
    # Given: an authenticated user.
    login_payload = _signup_and_login(
        integration_client,
        email="apikey-user@example.com",
        password=VALID_PASSWORD,
    )
    access_token = login_payload["access_token"]
    auth_headers = {"Authorization": f"Bearer {access_token}"}

    # When: the user creates an API key.
    create_response = integration_client.post(
        "/api/v1/api-keys",
        json={**API_KEY_CREATE_PAYLOAD, "name": "integration-key"},
        headers=auth_headers,
    )
    # Then: key creation contract is returned.
    assert create_response.status_code == 200
    create_payload = create_response.json()
    assert create_payload["api_key"].startswith("sk_live_")
    assert create_payload["key"]["name"] == "integration-key"
    assert create_payload["key"]["request_count"] == 0
    assert create_payload["key"]["expires_at"] is None

    # When: the user lists API keys.
    list_response = integration_client.get("/api/v1/api-keys", headers=auth_headers)
    # Then: one created key is present.
    assert list_response.status_code == 200
    assert len(list_response.json()["items"]) == 1
    assert list_response.json()["items"][0]["request_count"] == 0


def test_api_key_can_access_protected_route(integration_client: TestClient):
    """Scenario: issued API key can authenticate protected route access."""
    # Given: an authenticated user.
    login_payload = _signup_and_login(
        integration_client,
        email="key-auth-user@example.com",
        password=VALID_PASSWORD,
    )
    access_token = login_payload["access_token"]
    bearer_headers = {"Authorization": f"Bearer {access_token}"}

    # When: the user creates an API key.
    create_response = integration_client.post(
        "/api/v1/api-keys",
        json={**API_KEY_CREATE_PAYLOAD, "name": "key-auth"},
        headers=bearer_headers,
    )
    api_key_value = create_response.json()["api_key"]

    # And: the key is used for protected /me route.
    me_response = integration_client.get("/api/v1/auth/me", headers={"X-API-Key": api_key_value})
    # Then: request is authenticated by API key.
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "key-auth-user@example.com"

    # When: user lists keys after API-key-authenticated access.
    list_response = integration_client.get("/api/v1/api-keys", headers=bearer_headers)
    # Then: request counter has incremented.
    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["request_count"] >= 1


def test_legacy_key_counts_parallel_uses_and_rejects_expiry(integration_client):
    """Existing digests remain valid and every concurrent request counts once."""
    owner = _signup_and_login(integration_client, "legacy@example.com", VALID_PASSWORD)["user"][
        "id"
    ]
    raw = "sk_live_legacy-key-fixture"
    digest = hmac.new(session_config.SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()

    async def scenario():
        async with get_db() as db:
            row = APIKey(user_id=owner, name="legacy", key_prefix=raw[:12], key_hash=digest)
            db.add(row)
            await db.commit()
            key_id = row.id

        users = await asyncio.gather(*(api_key(f" {raw} ") for _ in range(6)))
        assert all(user.id == owner and user.has_password for user in users)
        async with get_db() as db:
            row = await db.get(APIKey, key_id)
            assert row.request_count == 6 and row.last_used_at is not None
            row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
            await db.commit()

    asyncio.run(scenario())
    for invalid in (raw, "  "):
        result = integration_client.get("/api/v1/auth/me", headers={"X-API-Key": invalid})
        assert result.status_code == 401
        assert result.json()["detail"]["error"] == "API_KEY_INVALID"

    async def count():
        async with get_db() as db:
            return await db.scalar(select(APIKey.request_count).where(APIKey.key_hash == digest))

    assert asyncio.run(count()) == 6


def test_key_events_follow_commit_and_exclude_secrets(integration_client, monkeypatch):
    """Only the create response can carry the secret. Failed writes publish nothing."""
    client = integration_client
    login = _signup_and_login(client, "events@example.com", VALID_PASSWORD)
    headers = {"Authorization": "Bearer " + login["access_token"]}
    events = []

    async def publish(*, event_bus, user_id, event_type, payload):
        assert user_id == login["user"]["id"]
        key = payload["api_key"]
        async with get_db() as db:
            stored = await db.get(APIKey, key["id"])
            if event_type == "api_key.deleted":
                assert stored is None
            else:
                assert stored is not None
                assert bool(stored.revoked_at) == bool(key["revoked_at"])
        events.append((event_type, key))

    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)
    path = "/api/v1/api-keys"
    result = client.post(path, headers=headers, json={"name": " event-key "})
    assert result.status_code == 200
    raw = result.json()["api_key"]
    key = result.json()["key"]
    assert key["key_prefix"] == raw[:12]
    assert key["name"] == "event-key"
    expected = hmac.new(
        session_config.SECRET_KEY.encode(), raw.encode(), hashlib.sha256
    ).hexdigest()

    async def verify_storage():
        async with get_db() as db:
            row = await db.get(APIKey, key["id"])
            assert row.key_hash == expected

    asyncio.run(verify_storage())
    duplicate = client.post(path, headers=headers, json={"name": "event-key"})
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["error"] == "API_KEY_NAME_ALREADY_EXISTS"
    target = f"{path}/{key['id']}"
    other = _signup_and_login(client, "other-key-owner@example.com", VALID_PASSWORD)
    other_headers = {"Authorization": "Bearer " + other["access_token"]}
    assert (
        client.patch(target + "/status", headers=other_headers, json={"enabled": False}).status_code
        == 404
    )
    assert client.delete(target, headers=other_headers).status_code == 404
    disabled = client.patch(target + "/status", headers=headers, json={"enabled": False}).json()
    repeated = client.patch(target + "/status", headers=headers, json={"enabled": False}).json()
    assert disabled["revoked_at"] and disabled["revoked_at"] == repeated["revoked_at"]
    assert client.delete(target, headers=headers).status_code == 200
    assert [event for event, _ in events] == [
        "api_key.created",
        "api_key.status_updated",
        "api_key.status_updated",
        "api_key.deleted",
    ]
    for _, metadata in events:
        assert set(metadata) == set(key)
        assert raw not in str(metadata) and expected not in str(metadata)


def test_disabled_owner_rolls_back_key_use(integration_client):
    """Key usage and the active-account check share the transaction."""
    client = integration_client
    login = _signup_and_login(client, "disabled-owner@example.com", VALID_PASSWORD)
    headers = {"Authorization": "Bearer " + login["access_token"]}
    created = client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "disabled-owner"}
    ).json()

    async def disable():
        async with get_db() as db:
            owner = await db.get(User, login["user"]["id"])
            owner.is_active = False
            await db.commit()

    asyncio.run(disable())
    result = client.get("/api/v1/auth/me", headers={"X-API-Key": created["api_key"]})
    assert result.status_code == 404 and result.json()["detail"]["error"] == "USER_NOT_FOUND"

    async def verify():
        async with get_db() as db:
            row = await db.get(APIKey, created["key"]["id"])
            assert row.request_count == 0 and row.last_used_at is None

    asyncio.run(verify())
