from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.http.dependencies.authentication import get_current_user
from app.main import register_exception_handlers
from app.routers.common.responses import UserResponse
from app.routers.v1 import developer_access
from app.routers.v1.developer_access import APIKeyResponse
from tests.fixtures.api_contract_data import API_KEY_CREATE_PAYLOAD

pytestmark = pytest.mark.api_test


@pytest.fixture(autouse=True)
def key_actions(monkeypatch):
    key = APIKeyResponse(
        id=1,
        name="local-dev",
        key_prefix="sk_live_abcd",
        created_at=datetime.now(UTC),
        request_count=0,
        last_used_at=None,
        expires_at=None,
        revoked_at=None,
    )
    monkeypatch.setattr(
        developer_access.CreateAPIKey,
        "execute",
        AsyncMock(
            side_effect=lambda data: SimpleNamespace(
                api_key="sk_live_secret_for_test", key=key.model_copy(update={"name": data.name})
            )
        ),
    )
    monkeypatch.setattr(
        developer_access.ListAPIKeys,
        "execute",
        AsyncMock(return_value=SimpleNamespace(items=[key])),
    )
    monkeypatch.setattr(
        developer_access.DeleteAPIKey, "execute", AsyncMock(return_value=SimpleNamespace(key=key))
    )
    monkeypatch.setattr(
        developer_access.UpdateAPIKeyStatus,
        "execute",
        AsyncMock(
            side_effect=lambda data: SimpleNamespace(
                key=key.model_copy(
                    update={"revoked_at": None if data.enabled else datetime.now(UTC)}
                )
            )
        ),
    )


def create_api_key_test_client(user: UserResponse, with_user_auth: bool = True) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(developer_access.router, prefix="/api/v1/api-keys")
    if with_user_auth:
        app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def test_create_api_key_success(sample_user: UserResponse):
    """Scenario: create API key route returns generated key payload."""
    client = create_api_key_test_client(sample_user)

    # Given/When: authenticated user requests key creation.
    response = client.post("/api/v1/api-keys", json=API_KEY_CREATE_PAYLOAD)

    # Then: created key contract is returned.
    assert response.status_code == 200
    assert response.json()["key"]["name"] == "local-dev"


def test_list_api_keys_success(sample_user: UserResponse):
    """Scenario: list route returns API key collection."""
    client = create_api_key_test_client(sample_user)

    # When: authenticated user requests key list.
    response = client.get("/api/v1/api-keys")

    # Then: list payload includes one fake key.
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1


def test_update_api_key_status_success(sample_user: UserResponse):
    """Scenario: status update route returns revoked timestamp when disabled."""
    client = create_api_key_test_client(sample_user)

    # Given/When: authenticated user disables key.
    response = client.patch("/api/v1/api-keys/1/status", json={"enabled": False})

    # Then: response reflects disabled state.
    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["revoked_at"] is not None


def test_delete_api_key_success(sample_user: UserResponse):
    """Scenario: delete route returns deleted API key payload."""
    client = create_api_key_test_client(sample_user)

    # Given/When: authenticated user deletes key id=1.
    response = client.delete("/api/v1/api-keys/1")

    # Then: deleted key contract is returned.
    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["name"] == "local-dev"


def test_api_key_routes_require_authentication(sample_user: UserResponse):
    """Scenario: protected API key route rejects unauthenticated request."""
    client = create_api_key_test_client(sample_user, with_user_auth=False)

    # When: list endpoint is called without auth dependency override.
    response = client.get("/api/v1/api-keys")

    # Then: invalid token domain error is returned.
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "INVALID_TOKEN"


def test_list_contract_does_not_expose_key_material():
    from app.routers.v1.developer_access import APIKeysResponse

    key = SimpleNamespace(
        id=1,
        name="test",
        key_prefix="prefix",
        created_at=datetime.now(UTC),
        request_count=0,
        key_hash="private",
        api_key="private",
    )
    result = APIKeysResponse.model_validate(SimpleNamespace(items=(key,)), from_attributes=True)
    assert "private" not in result.model_dump_json()
