import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.cli.manage_user_role import change_role
from app.infrastructure.database.provider import get_db
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.user.common.infrastructure.schema import User
from app.routers.common.types import UserRole
from tests.fixtures.payload_data import build_login_payload, build_signup_payload


@pytest.mark.primary_data
def test_admin_directory_access_filters_and_login_metadata(integration_client):
    """Scenario: authorized operators see a paginated directory with the latest linked-provider login."""
    # Given: two users, one promoted admin, and linked provider metadata.
    client = integration_client
    endpoint = "/api/v1/auth/admin/users"
    assert client.get(endpoint).status_code == 401
    for email in ("admin@example.com", "member@example.com"):
        assert (
            client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
            == 200
        )
    member_login = client.post(
        "/api/v1/auth/login", json=build_login_payload(email="member@example.com")
    )
    member_headers = {"Authorization": f"Bearer {member_login.json()['access_token']}"}
    assert client.get(endpoint, headers=member_headers).status_code == 403
    asyncio.run(change_role("admin@example.com", UserRole.ADMIN))
    login = client.post("/api/v1/auth/login", json=build_login_payload(email="admin@example.com"))
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    async def seed_metadata():
        async with get_db() as db:
            user = await db.scalar(select(User).where(User.email == "member@example.com"))
            user.is_active = False
            user.name = "Member 100%"
            identities = (
                await db.scalars(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
            ).all()
            identities[0].last_login_at = datetime(2026, 1, 1, tzinfo=UTC)
            db.add(
                AuthIdentity(
                    user_id=user.id,
                    provider="google",
                    identifier="linked-google",
                    last_login_at=datetime(2026, 2, 1, tzinfo=UTC),
                    last_login_ip="192.0.2.1",
                    last_login_user_agent="private-agent",
                )
            )
            await db.commit()

    asyncio.run(seed_metadata())
    # When: fetching a single-page slice, then literal search and role/status filters.
    result = client.get(endpoint, headers=headers, params={"page_size": 1}).json()
    assert result["total"] == 2
    assert len(result["items"]) == 1
    assert result["summary"] == {
        "total_users": 2,
        "active_users": 1,
        "admin_users": 1,
        "manager_users": 0,
    }
    assert (
        result["summary"]
        == client.get("/api/v1/auth/admin/user-role-stats", headers=headers).json()
    )
    member = result["items"][0]
    assert member["email"] == "member@example.com"
    assert member["login_providers"] == ["email", "google"]
    assert member["last_login_at"].startswith("2026-02-01")
    assert set(member) == {
        "id",
        "email",
        "name",
        "role",
        "is_active",
        "is_verified",
        "created_at",
        "last_login_at",
        "login_providers",
    }
    filtered = client.get(
        endpoint, headers=headers, params={"search": "100%", "role": "user", "is_active": False}
    ).json()
    assert filtered["total"] == 1
    assert filtered["summary"] == result["summary"]
    second = client.get(endpoint, headers=headers, params={"page": 2, "page_size": 1}).json()
    assert [item["email"] for item in second["items"]] == ["admin@example.com"]
    assert (
        client.get(endpoint, headers=headers, params={"search": "no-match"}).json()["items"] == []
    )
    assert client.get(endpoint, headers=headers, params={"role": "admin"}).json()["total"] == 1
    assert (
        client.get(endpoint, headers=headers, params={"page": 3, "page_size": 1}).json()["items"]
        == []
    )
    # Then: shared query aliases preserve defaults, normalization and literal matching.
    default_page = client.get(endpoint, headers=headers).json()
    assert default_page["page"] == 1
    assert default_page["page_size"] == 20
    assert (
        client.get(endpoint, headers=headers, params={"search": "  MEMBER  "}).json()["total"] == 1
    )
    assert client.get(endpoint, headers=headers, params={"search": "   "}).json()["total"] == 2
    assert client.get(endpoint, headers=headers, params={"search": "_"}).json()["total"] == 0
    assert client.get(endpoint, headers=headers, params={"page_size": 100}).status_code == 200
    assert client.get(endpoint, headers=headers, params={"search": "x" * 200}).status_code == 200
    # Then: bounded pagination/filter validation rejects malformed queries.
    for params in (
        {"page": 0},
        {"page": "abc"},
        {"page_size": 0},
        {"page_size": 101},
        {"role": "owner"},
        {"search": "x" * 201},
    ):
        assert client.get(endpoint, headers=headers, params=params).status_code == 422


@pytest.mark.primary_data
def test_directory_keeps_users_without_login_identities(integration_client):
    # Given an authorized reader and a user with no linked login method.
    client = integration_client
    email = "reader@example.com"
    assert (
        client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
        == 200
    )
    asyncio.run(change_role(email, UserRole.MANAGER))
    login = client.post("/api/v1/auth/login", json=build_login_payload(email=email))
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    async def seed_unlinked_user():
        async with get_db() as db:
            db.add(User(email="unlinked@example.com", name="Unlinked"))
            await db.commit()

    asyncio.run(seed_unlinked_user())
    # When filtering by a literal substring, only the unlinked account matches.
    endpoint = "/api/v1/auth/admin/users"
    params = {"search": "unlinked", "page_size": 1}
    first = client.get(endpoint, headers=headers, params=params).json()
    second = client.get(endpoint, headers=headers, params={**params, "page": 2}).json()

    # Then login details are empty and pagination never drops the global statistics.
    (item,) = first["items"]
    assert item["email"] == "unlinked@example.com"
    assert item["login_providers"] == []
    assert item["last_login_at"] is None
    assert first["summary"]["manager_users"] == 1
    assert first["summary"]["total_users"] == 2
    assert second == {**first, "items": [], "page": 2, "total": 1}
    assert first["total"] == 1
