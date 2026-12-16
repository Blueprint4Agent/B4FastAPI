import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from app.common.domain.email import InvalidEmail
from app.modules.auth.credential.domain.password import Password
from app.modules.auth.credential.exceptions import InvalidPassword
from app.modules.user.account.domain.entity import User
from app.modules.user.account.exceptions import EmailNotVerified, InvalidCredentials
from app.modules.user.account.infrastructure.repository import SqlAccountRepository
from app.modules.user.account.interface import UserInfo
from app.modules.user.account.module import AccountModuleImpl
from app.modules.user.account.repository import AccountRepository
from app.usecases.my_account.change_password import ChangePassword, Input


def account(*, active: bool) -> User:
    return User(
        id=7,
        email="account@example.org",
        name="Example",
        role="user",
        created_at=datetime.now(UTC),
        is_verified=False,
        is_active=active,
        profile_image_url=None,
        keyboard_shortcuts=None,
        bio=None,
        location=None,
    )


@pytest.mark.parametrize("row", [None, account(active=False)])
def test_unavailable_account_stops_password_change_before_external_work(row):
    """Scenario: the module rejects missing or inactive accounts before proof consumption."""
    repository = AsyncMock(spec=AccountRepository)
    repository.find_by_id.return_value = row
    credential, verification, session = AsyncMock(), AsyncMock(), AsyncMock()
    operation = ChangePassword(
        AccountModuleImpl(repository), credential, verification, session, Mock()
    )

    with pytest.raises(InvalidCredentials):
        asyncio.run(operation.execute(Input(user_id=7, code="123456", password="NewPassword1!")))

    repository.find_by_id.assert_awaited_once_with(7)
    assert not credential.mock_calls
    assert not verification.mock_calls
    assert not session.mock_calls


def test_user_module_applies_login_policy_and_only_returns_public_info():
    repository = AsyncMock(spec=AccountRepository)
    module = AccountModuleImpl(repository)
    repository.find_by_id.return_value = account(active=False)
    assert asyncio.run(module.login(7, verification_required=True)) is None
    repository.find_by_id.return_value = account(active=True)
    with pytest.raises(EmailNotVerified):
        asyncio.run(module.login(7, verification_required=True))
    assert isinstance(asyncio.run(module.get_by_id(7)), UserInfo)
    assert isinstance(asyncio.run(module.login(7, verification_required=False)), UserInfo)


def test_registration_and_password_policies_run_without_http():
    repository = AsyncMock(spec=AccountRepository)
    with pytest.raises(InvalidEmail):
        asyncio.run(
            AccountModuleImpl(repository).create("invalid", "Example", verification_required=True)
        )
    repository.create.assert_not_awaited()
    with pytest.raises(InvalidPassword):
        Password("weakpassword")
    assert Password("A1!" + "x" * 21).value.endswith("x" * 21)


@pytest.mark.parametrize("dialect", ["sqlite", "postgresql"])
def test_only_change_guard_requests_write_protection(dialect):
    """Scenario: ordinary reads remain separate from the protected account check."""
    db = Mock(scalar=AsyncMock(return_value=None), execute=AsyncMock())
    db.get_bind.return_value.dialect.name = dialect
    repository = SqlAccountRepository(lambda: db)
    assert asyncio.run(repository.find_by_id(7)) is None
    db.execute.assert_not_awaited()
    query = db.scalar.await_args.args[0]
    assert "FOR UPDATE" not in str(query.compile(dialect=postgresql.dialect()))

    protected = SqlAccountRepository(lambda: db, for_change=True)
    assert asyncio.run(protected.find_by_id(7)) is None
    if dialect == "sqlite":
        db.execute.assert_awaited_once()
        assert str(db.execute.await_args.args[0]) == "BEGIN IMMEDIATE"
    else:
        db.execute.assert_not_awaited()
        query = db.scalar.await_args.args[0]
        assert "FOR UPDATE" in str(query.compile(dialect=postgresql.dialect()))
