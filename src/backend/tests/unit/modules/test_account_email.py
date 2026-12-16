import asyncio
from unittest.mock import AsyncMock

import pytest

from app.common.domain.email import Email, InvalidEmail
from app.modules.auth.identity.module import IdentityModuleImpl
from app.modules.auth.identity.repository import IdentityRepository
from app.modules.user.account.domain.policy import UserPolicy


@pytest.mark.parametrize("value", ["", "user@invalid", "a@@b.c", " a@b.c", "a" * 252 + "@b.c"])
def test_invalid_email_stops_identity_and_user_operations(value):
    """Scenario: invalid email addresses cannot reach the identity repository."""
    # Given: an identity module without an HTTP layer.
    repository = AsyncMock(spec=IdentityRepository)
    identity = IdentityModuleImpl(repository)
    # When: malformed addresses are used in account operations.
    with pytest.raises(InvalidEmail):
        asyncio.run(identity.resolve_email(value))
    with pytest.raises(InvalidEmail):
        asyncio.run(identity.register_email(1, value))
    with pytest.raises(InvalidEmail):
        UserPolicy.require_confirmation(True, "a@b.c", value)
    # Then: no identity query or registration was attempted.
    assert not repository.mock_calls


def test_email_preserves_case_and_accepts_the_length_limit():
    """Scenario: validation leaves stored identifiers unchanged."""
    # Given: a 255-character address.
    original = "A" * 251 + "@B.c"
    # When: creating the shared email value.
    email = Email(original)
    # Then: no implicit case conversion or disclosure in the repr.
    assert email.value == original
    assert original not in repr(email)


def test_identity_forwards_same_validated_email_to_repository():
    """Scenario: a validated address crosses the identity boundary unchanged."""
    # Given: one already validated email address.
    email = Email("CaseSensitive@example.com")
    repository = AsyncMock(spec=IdentityRepository)
    identity = IdentityModuleImpl(repository)
    # When: resolving and registering it.
    asyncio.run(identity.resolve_email(email))
    asyncio.run(identity.register_email(1, email))
    # Then: both calls pass the same value object to persistence.
    assert repository.resolve_email.await_args.args[0] is email
    assert repository.register_email.await_args.args[1] is email
