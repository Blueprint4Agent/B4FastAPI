import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from app.models import api_key  # noqa: F401 - register the existing User.api_keys mapping
from app.modules.user.exceptions import InvalidCredentials
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.module import UserModuleImpl
from app.modules.user.repository import UserRepository
from app.usecases.change_password import ChangePassword, Input


def test_inactive_account_stops_password_change_before_external_work():
    """Scenario: reject an inactive account before consuming proof or changing sessions."""
    repository = AsyncMock(spec=UserRepository)
    repository.is_active_for_change.return_value = False
    credential, verification, session = AsyncMock(), AsyncMock(), AsyncMock()
    operation = ChangePassword(UserModuleImpl(repository), credential, verification, session)

    with pytest.raises(InvalidCredentials):
        asyncio.run(operation.execute(Input(user_id=7, code="123456", password="NewPassword1!")))

    repository.is_active_for_change.assert_awaited_once_with(7)
    assert not credential.mock_calls
    assert not verification.mock_calls
    assert not session.mock_calls


@pytest.mark.parametrize("dialect", ["sqlite", "postgresql"])
def test_only_change_guard_requests_write_protection(dialect):
    """Scenario: login reads remain separate from the protected account check."""
    db = Mock(scalar=AsyncMock(return_value=None), execute=AsyncMock())
    db.get_bind.return_value.dialect.name = dialect
    repository = SqlUserRepository(db)

    assert asyncio.run(repository.active(7)) is None
    db.execute.assert_not_awaited()
    query = db.scalar.await_args.args[0]
    assert "FOR UPDATE" not in str(query.compile(dialect=postgresql.dialect()))

    db.scalar.return_value = 7
    asyncio.run(UserModuleImpl(repository).ensure_active(7))
    if dialect == "sqlite":
        db.execute.assert_awaited_once()
        assert str(db.execute.await_args.args[0]) == "BEGIN IMMEDIATE"
    else:
        db.execute.assert_not_awaited()
        query = db.scalar.await_args.args[0]
        assert "FOR UPDATE" in str(query.compile(dialect=postgresql.dialect()))
