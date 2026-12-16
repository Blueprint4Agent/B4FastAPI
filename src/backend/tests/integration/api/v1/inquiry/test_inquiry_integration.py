import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.inquiry.infrastructure.schema import InquiryMessageRow, InquiryRow
from app.modules.notification.inbox.module import InboxModuleImpl
from app.modules.user.common.infrastructure.schema import User
from app.routers.v1.inquiries import InquiryCreate
from app.usecases.inquiry.create import CreateInquiry, Input as CreateInquiryInput
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

pytestmark = pytest.mark.primary_data


def test_private_inquiry_lifecycle_and_notifications(integration_client, monkeypatch):
    client = integration_client
    publish = AsyncMock()
    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)
    headers = []
    for email in [
        "support-owner@example.com",
        "support-other@example.com",
        "support-admin@example.com",
    ]:
        assert (
            client.post("/api/v1/auth/signup", json=build_signup_payload(email=email)).status_code
            == 200
        )
        token = client.post("/api/v1/auth/login", json=build_login_payload(email=email)).json()[
            "access_token"
        ]
        headers.append({"Authorization": f"Bearer {token}"})

    async def roles():
        async with get_db() as db:
            users = (await db.scalars(select(User).order_by(User.id))).all()
            users[1].role = "manager"
            users[2].role = "admin"
            await db.commit()

    asyncio.run(roles())
    assert client.get("/api/v1/inquiries").status_code == 401
    form = {
        "subject": "Invoice question",
        "body": "Please check my plan.",
        "request_id": str(uuid4()),
    }
    created = client.post("/api/v1/inquiries", headers=headers[0], json=form)
    assert created.status_code == 200
    row = created.json()
    assert row["status"] == "open" and len(row["messages"]) == 1
    inquiry_id = row["id"]
    assert (
        client.post("/api/v1/inquiries", headers=headers[0], json=form).json()["id"] == inquiry_id
    )
    assert client.get("/api/v1/inquiries", headers=headers[0]).json()["total"] == 1
    assert client.get("/api/v1/inquiries", headers=headers[1]).json()["total"] == 0
    assert client.get(f"/api/v1/inquiries/{inquiry_id}", headers=headers[1]).status_code == 404
    assert client.get("/api/v1/inquiries/admin", headers=headers[1]).status_code == 403
    assert client.get("/api/v1/inquiries/admin", headers=headers[2]).json()["total"] == 1
    assert (
        client.get("/api/v1/inquiries/admin", headers=headers[2]).headers["cache-control"]
        == "no-store"
    )
    assert (
        client.get("/api/v1/inbox", headers=headers[2]).json()["items"][0]["kind"]
        == "inquiry_received"
    )
    reply = {"body": "Your plan is active.", "request_id": str(uuid4())}
    path = f"/api/v1/inquiries/{inquiry_id}/messages"
    assert client.post(path, headers=headers[1], json=reply).status_code == 404
    answer = client.post(path, headers=headers[2], json=reply)
    assert answer.status_code == 200 and answer.json()["messages"][-1]["author_role"] == "admin"
    assert len(client.post(path, headers=headers[2], json=reply).json()["messages"]) == 2
    assert (
        client.get("/api/v1/inbox", headers=headers[0]).json()["items"][0]["kind"]
        == "inquiry_reply"
    )
    status_path = f"/api/v1/inquiries/{inquiry_id}/status"
    assert (
        client.patch(status_path, headers=headers[0], json={"status": "closed"}).status_code == 403
    )
    assert (
        client.patch(status_path, headers=headers[2], json={"status": "closed"}).status_code == 200
    )
    publish.reset_mock()
    assert (
        client.patch(status_path, headers=headers[2], json={"status": "closed"}).status_code == 200
    )
    assert len(client.post(path, headers=headers[2], json=reply).json()["messages"]) == 2
    publish.assert_not_awaited()
    assert (
        client.post(
            path, headers=headers[0], json={"body": "Again", "request_id": str(uuid4())}
        ).status_code
        == 409
    )
    assert (
        client.get("/api/v1/inquiries/admin?status=closed", headers=headers[2]).json()["total"] == 1
    )
    assert client.patch(status_path, headers=headers[2], json={"status": "open"}).status_code == 200
    assert (
        client.post(
            path, headers=headers[0], json={"body": "Thank you", "request_id": str(uuid4())}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/inquiries", headers=headers[0], json={**form, "subject": "  "}
        ).status_code
        == 422
    )

    async def fill_thread():
        async with get_db() as db:
            db.add_all(
                [
                    InquiryMessageRow(
                        inquiry_id=inquiry_id,
                        author_role="user",
                        body="More",
                        request_id=str(uuid4()),
                    )
                    for _ in range(197)
                ]
            )
            await db.commit()

    asyncio.run(fill_thread())
    publish.reset_mock()
    full = client.post(path, headers=headers[0], json={"body": "More", "request_id": str(uuid4())})
    assert full.status_code == 409 and "INQUIRY_THREAD_FULL" in full.text
    publish.assert_not_awaited()


def test_inbox_failure_rolls_back_inquiry(integration_client, monkeypatch):
    email = "atomic-support@example.com"
    assert (
        integration_client.post(
            "/api/v1/auth/signup", json=build_signup_payload(email=email)
        ).status_code
        == 200
    )
    publish = AsyncMock()
    monkeypatch.setattr("app.infrastructure.realtime.provider.publish_user_notification", publish)
    record = InboxModuleImpl.record

    def fail_after_record(self, **kwargs):
        record(self, **kwargs)
        raise RuntimeError("inbox failed")

    monkeypatch.setattr(InboxModuleImpl, "record", fail_after_record)

    async def exercise():
        async with get_db() as db:
            uid = await db.scalar(select(User.id).where(User.email == email))
        form = InquiryCreate(request_id=uuid4(), subject="Atomic", body="Private")
        with pytest.raises(RuntimeError, match="inbox failed"):
            (
                await container()
                .resolve(CreateInquiry)
                .execute(CreateInquiryInput(uid, str(form.request_id), form.subject, form.body))
            )
        async with get_db() as db:
            assert await db.scalar(select(InquiryRow.id).where(InquiryRow.user_id == uid)) is None
            assert (
                await db.scalar(
                    select(InquiryMessageRow.id).where(InquiryMessageRow.author_id == uid)
                )
                is None
            )

    asyncio.run(exercise())
    publish.assert_not_awaited()
