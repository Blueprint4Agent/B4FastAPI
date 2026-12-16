import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import delete, select

from app.config.runtime import billing_config, mail_config
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.session.interface import SessionModule
from app.modules.billing.subscription.interface import BillingSubscriptionModule
from app.modules.notification.inbox.domain.message import Message
from app.modules.notification.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.notification.inbox.infrastructure.schema import InboxRow as InboxNotification
from app.modules.notification.inbox.interface import InboxModule
from app.modules.user.account.interface import AccountModule
from app.modules.user.common.infrastructure.schema import User
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

pytestmark = pytest.mark.primary_data


@pytest.mark.parametrize("provider", ["email", "google"])
def test_account_welcome_uses_configured_brand(integration_client, monkeypatch, provider):
    # Given: isolated persistence and a configured project identity.
    from app.usecases.registration.register_user import Input as RegisterUserInput, RegisterUser

    monkeypatch.setattr(mail_config, "EMAIL_BRAND_NAME", "Acme")

    async def create_and_read():
        if provider == "email":
            user = (
                await container()
                .resolve(RegisterUser)
                .execute(
                    RegisterUserInput(
                        language="en",
                        email="brand@example.com",
                        name="Example",
                        password="Password123!",
                    )
                )
            )
        else:
            identities = container().resolve(IdentityModule)
            users = container().resolve(AccountModule)

            session = container().resolve(SessionModule)
            from app.modules.auth.oauth.interface import OAuthModule, OAuthProfile
            from app.usecases.oauth.complete_login import CompleteOAuthLogin, Input

            oauth = Mock(spec=OAuthModule)
            oauth.authenticate.return_value = OAuthProfile(
                "fixture-id", "brand@example.com", "Example"
            )
            monkeypatch.setattr(session, "store", AsyncMock())
            operation = CompleteOAuthLogin(
                oauth,
                identities,
                users,
                container().resolve(InboxModule),
                session,
                AsyncMock(),
                Mock(),
                Mock(),
            )
            result = await operation.execute(
                Input(provider, "fixture", "state", "https://example.com", "127.0.0.1", None, "en"),
            )
        user_id = user.id if provider == "email" else result.user_id
        async with get_db() as db:
            return await db.scalar(
                select(InboxNotification).where(InboxNotification.user_id == user_id)
            )

    # When: either creation path commits its existing welcome notification.
    welcome = asyncio.run(create_and_read())
    # Then: raw storage/API text is branded independently of frontend translation.
    assert welcome.title == "Welcome to Acme"
    assert welcome.body == "Your account is ready. Welcome to Acme."


def test_inbox_ownership_read_idempotency_and_high_water(integration_client, monkeypatch):
    """Scenario: even an admin reads only their inbox and bulk reads spare new arrivals."""
    client = integration_client
    assert client.get("/api/v1/inbox").status_code == 401
    headers = []
    for email in ["owner@example.com", "other@example.com"]:
        assert (
            client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
            == 200
        )
        login = client.post("/api/v1/auth/login", json=build_login_payload(email=email)).json()
        headers.append({"Authorization": "Bearer " + login["access_token"]})

    async def seed():
        async with get_db() as db:
            welcomes = (await db.scalars(select(InboxNotification))).all()
            assert len(welcomes) == 2 and all(row.kind == "welcome" for row in welcomes)
            await db.execute(delete(InboxNotification))
            users = (await db.scalars(select(User).order_by(User.id))).all()
            users[1].role = "admin"
            for owner in users:
                SqlInboxRepository(lambda: db, get_db).add(
                    owner.id, Message("test", "Update", "Stored message", None)
                )
            await db.commit()
            return users[0].id

    owner = asyncio.run(seed())
    # Given: a committed record for each owner and best-effort realtime publication.
    publish = AsyncMock()
    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)
    first = client.get("/api/v1/inbox", headers=headers[0])
    assert first.headers["cache-control"] == "no-store"
    data = first.json()
    assert data["total"] == 1 and data["summary"]["unread_count"] == 1
    key = data["items"][0]["id"]
    # When: another user, including an admin, guesses a private ID.
    denied = client.post(f"/api/v1/inbox/{key}/read", headers=headers[1])
    assert denied.status_code == 404
    assert denied.json()["detail"]["error"] == "INBOX_NOT_FOUND"
    publish.assert_not_awaited()
    assert client.get("/api/v1/inbox", headers=headers[1]).json()["items"][0]["id"] != key
    # Then: repeat reads are idempotent and do not move read_at.
    a = client.post(f"/api/v1/inbox/{key}/read", headers=headers[0]).json()
    b = client.post(f"/api/v1/inbox/{key}/read", headers=headers[0]).json()
    assert a["read_at"] == b["read_at"]
    assert (
        client.get("/api/v1/inbox", params={"unread_only": True}, headers=headers[0]).json()[
            "items"
        ]
        == []
    )

    async def later():
        async with get_db() as db:
            SqlInboxRepository(lambda: db, get_db).add(
                owner, Message("test", "New", "Arrived after snapshot", None)
            )
            await db.commit()

    asyncio.run(later())
    result = client.post("/api/v1/inbox/read-all", headers=headers[0], json={"through_id": key})
    assert result.status_code == 200 and result.json()["unread_count"] == 1
    assert (
        client.post(
            "/api/v1/inbox/read-all", headers=headers[0], json={"through_id": -1}
        ).status_code
        == 422
    )
    assert publish.await_count == 3

    # Deleting an owner removes inbox contents, independent of browser state.
    async def delete_owner():
        async with get_db() as db:
            row = await db.get(User, owner)
            await db.delete(row)
            await db.commit()
            assert not (
                await db.scalars(
                    select(InboxNotification).where(InboxNotification.user_id == owner)
                )
            ).all()

    asyncio.run(delete_owner())


def test_confirmed_billing_inbox_without_email_is_deduplicated(integration_client, monkeypatch):
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    import stripe

    from app.usecases.billing_webhook.receive import Input as ReceiveWebhookInput, ReceiveWebhook

    client = integration_client
    email = "billing-inbox@example.com"
    assert (
        client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
        == 200
    )
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", True)
    monkeypatch.setattr(billing_config, "STRIPE_SECRET_KEY", "sk_test_fixture")
    monkeypatch.setattr(billing_config, "STRIPE_WEBHOOK_SECRET", "whsec_fixture")
    obj = {
        "id": "sub_fixture",
        "customer": "cus_fixture",
        "status": "active",
        "livemode": False,
        "items": {"data": [{"price": {"id": "price_MONTHLY_KRW"}}]},
    }
    from app.modules.billing.common.infrastructure.stripe.mapper import subscription

    provider = SimpleNamespace(get_subscription=AsyncMock(return_value=subscription(obj)))

    @asynccontextmanager
    async def context(self):
        yield provider

    monkeypatch.setattr("app.modules.billing.webhook.module.payment_session", context)

    monkeypatch.setattr(
        container().resolve(BillingSubscriptionModule), "sync_subscription", AsyncMock()
    )
    publish = AsyncMock()
    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)

    async def scenario():
        async with get_db() as db:
            user = await db.scalar(select(User).where(User.email == email))
        monkeypatch.setattr(
            "app.modules.billing.common.infrastructure.repository.SqlCustomerRepository.owner_id",
            AsyncMock(return_value=user.id),
        )
        payload = {
            "id": "evt_plan",
            "type": "customer.subscription.updated",
            "livemode": False,
            "data": {
                "object": obj,
                "previous_attributes": {"items": {"data": [{"price": {"id": "price_old"}}]}},
            },
        }
        monkeypatch.setattr(
            stripe.Webhook,
            "construct_event",
            lambda *args: stripe.StripeObject.construct_from(payload, None),
        )

        async def chunks():
            yield b"fixture"

        await container().resolve(ReceiveWebhook).execute(ReceiveWebhookInput(chunks(), "fixture"))
        await container().resolve(ReceiveWebhook).execute(ReceiveWebhookInput(chunks(), "fixture"))
        async with get_db() as db:
            rows = (
                await db.scalars(
                    select(InboxNotification).where(InboxNotification.user_id == user.id)
                )
            ).all()
            assert [row.kind for row in rows] == ["welcome", "plan_changed"]
            assert rows[-1].body == "Plus"
        assert publish.await_count == 1
        # Pending changes must never be reported as applied.
        payload["id"] = "evt_pending"
        obj["pending_update"] = {"expires_at": 123}
        await container().resolve(ReceiveWebhook).execute(ReceiveWebhookInput(chunks(), "fixture"))
        assert publish.await_count == 1

    asyncio.run(scenario())


def test_selected_actions_are_private_and_deleted_delivery_stays_deduplicated(
    integration_client, monkeypatch
):
    from app.usecases.inbox.deliver import deliver

    client = integration_client
    monkeypatch.setattr(
        "app.infrastructure.realtime.provider.publish_user_notification", AsyncMock()
    )
    headers = []
    for email in ["delete-owner@example.com", "delete-other@example.com"]:
        client.post("/api/v1/auth/signup", json=build_signup_payload(email=email))
        token = client.post("/api/v1/auth/login", json=build_login_payload(email=email)).json()[
            "access_token"
        ]
        headers.append({"Authorization": f"Bearer {token}"})

    async def seed():
        async with get_db() as db:
            owner = await db.scalar(select(User).where(User.email == "delete-owner@example.com"))
        await deliver(
            key="billing-fixture",
            user_id=owner.id,
            kind="plan_changed",
            title="Plan changed",
            body="Private content",
            action_path="/settings?section=billing",
        )
        return owner.id

    owner_id = asyncio.run(seed())
    own = client.get("/api/v1/inbox", headers=headers[0]).json()["items"][0]["id"]
    other = client.get("/api/v1/inbox", headers=headers[1]).json()["items"][0]["id"]
    payload = {"notification_ids": [own, other]}
    assert (
        client.post("/api/v1/inbox/read-selected", headers=headers[0], json=payload).status_code
        == 200
    )
    assert client.get("/api/v1/inbox", headers=headers[1]).json()["items"][0]["read_at"] is None
    deleted = client.request("DELETE", "/api/v1/inbox/selected", headers=headers[0], json=payload)
    assert deleted.status_code == 200 and deleted.headers["cache-control"] == "no-store"
    assert client.post(f"/api/v1/inbox/{own}/read", headers=headers[0]).status_code == 404
    assert client.get("/api/v1/inbox", headers=headers[1]).json()["total"] == 1
    assert (
        client.request(
            "DELETE", "/api/v1/inbox/selected", headers=headers[0], json=payload
        ).status_code
        == 200
    )
    assert (
        client.request(
            "DELETE", "/api/v1/inbox/selected", headers=headers[0], json={"notification_ids": []}
        ).status_code
        == 422
    )
    assert client.request("DELETE", "/api/v1/inbox/selected", json=payload).status_code == 401

    async def retained_key():
        async with get_db() as db:
            row = await db.get(InboxNotification, own)
            assert row.deleted_at is not None
            assert row.title == row.body == "" and row.action_path is None
        assert not await deliver(
            key="billing-fixture",
            user_id=owner_id,
            kind="plan_changed",
            title="Replay",
            body="Do not recreate",
            action_path="/settings?section=billing",
        )

    asyncio.run(retained_key())


def test_inbox_rollback_does_not_publish(integration_client, monkeypatch):
    """Scenario: a failed summary after updating rows rolls back before realtime publication."""
    from app.modules.notification.inbox.infrastructure.repository import SqlInboxRepository
    from app.usecases.inbox.get_summary import GetSummary, Input as GetSummaryInput
    from app.usecases.inbox.read_all import Input as ReadAllInput, ReadAll

    client = integration_client
    email = "rollback-inbox@example.com"
    assert (
        client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
        == 200
    )
    publish = AsyncMock()
    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)

    async def scenario():
        # Given: one unread welcome item.
        async with get_db() as db:
            item = await db.scalar(select(InboxNotification))
            assert item.read_at is None
        # When: the second statement fails in the same transaction.
        with monkeypatch.context() as patch:
            patch.setattr(
                SqlInboxRepository,
                "summary",
                AsyncMock(side_effect=RuntimeError("summary unavailable")),
            )
            with pytest.raises(RuntimeError, match="summary unavailable"):
                (await container().resolve(ReadAll).execute(ReadAllInput(item.user_id, item.id)))
        # Then: the read mark and publication are both absent.
        publish.assert_not_awaited()
        assert (
            (await container().resolve(GetSummary).execute(GetSummaryInput(item.user_id))).summary
        ).unread_count == 1

    asyncio.run(scenario())


def test_inbox_swagger_error_is_specific_to_read(integration_client):
    """Scenario: only reading an individual inbox item exposes INBOX_NOT_FOUND."""
    from app.http.openapi import swagger_schema

    # Given / When: enrich the public schema for Swagger.
    paths = swagger_schema(integration_client.app)["paths"]
    # Then: the summary can still return the shared user error.
    responses = paths["/api/v1/inbox/{notification_id}/read"]["post"]["responses"]
    assert "INBOX_NOT_FOUND" in responses["404"]["content"]["application/json"]["examples"]
    summary = paths["/api/v1/inbox/summary"]["get"]["responses"]
    assert set(summary["404"]["content"]["application/json"]["examples"]) == {"USER_NOT_FOUND"}
