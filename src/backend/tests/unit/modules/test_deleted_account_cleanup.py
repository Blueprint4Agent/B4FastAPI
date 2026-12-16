"""Cleanup after a committed account deletion must not block independent operations."""

import asyncio
from unittest.mock import AsyncMock, Mock

from app.modules.auth.session.module import SessionModuleImpl
from app.modules.auth.verification.module import VerificationModuleImpl
from app.usecases.my_account.delete_account import DeleteAccount, Input, Output


def test_deleted_session_failure_allows_verification_cleanup_and_outbox_wakeup(caplog):
    # Given a committed deletion and a failed session store.
    sessions = AsyncMock()
    sessions.revoke_all.side_effect = OSError("offline")
    verification, notification = AsyncMock(), AsyncMock()
    operation = DeleteAccount(
        user=Mock(),
        verification=VerificationModuleImpl(verification),
        billing=Mock(),
        outbox=notification,
        photos=AsyncMock(),
        session=SessionModuleImpl(sessions, Mock()),
        access=Mock(),
    )
    # When post-commit actions run.
    asyncio.run(operation.after_commit(Input(42, "test@example.com", "123456", "en"), Output(None)))
    # Then each independent cleanup and notification is attempted once.
    sessions.revoke_all.assert_awaited_once_with(42)
    verification.clear.assert_awaited_once_with(42)
    notification.wake_delivery.assert_awaited_once_with()
    (record,) = [r for r in caplog.records if r.name == "uvicorn.app.recovery"]
    assert record.error_code == "SESSION_CLEANUP_FAILED"
    assert "offline" not in record.getMessage()
