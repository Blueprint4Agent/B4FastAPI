import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from app.modules.auth.verification.domain.code import VerificationCode
from app.modules.auth.verification.exceptions import InvalidVerificationCode
from app.modules.auth.verification.module import VerificationModuleImpl
from app.modules.billing.account.domain.address import Address
from app.modules.billing.account.exceptions import InvalidAddress
from app.modules.billing.account.module import BillingAccountModuleImpl
from app.modules.inquiry.domain.text import InquiryBody, InquirySubject
from app.modules.inquiry.exceptions import InvalidInquiryBody, InvalidInquirySubject
from app.modules.inquiry.module import InquiryModuleImpl
from app.modules.user.profile.domain.keyboard_shortcuts import KeyboardShortcuts
from app.modules.user.profile.exceptions import InvalidKeyboardShortcuts
from app.modules.user.profile.module import ProfileModuleImpl


@pytest.mark.parametrize("code", ["12345", "1234567", "１２３４５６", "1234 5", 123456])
def test_invalid_code_does_not_access_challenge(code):
    """Scenario: malformed input cannot consume a verification attempt."""
    # Given: direct access to both verification purposes.
    repository = AsyncMock()
    verification = VerificationModuleImpl(repository)
    # When: a malformed code is checked or consumed.
    for action in (
        verification.check_password_code,
        verification.consume_password_code,
        verification.check_deletion_code,
        verification.consume_deletion_code,
    ):
        with pytest.raises(InvalidVerificationCode):
            asyncio.run(action(1, code))
    # Then: the challenge store was never touched.
    repository.verify_code.assert_not_awaited()


def test_code_preserves_leading_zero_without_exposing_secret():
    """Scenario: codes retain six characters and stay out of repr."""
    # Given / When / Then: the code is preserved exactly.
    code = VerificationCode("012345")
    assert code.value == "012345"
    assert code.value not in repr(code)


def test_shortcuts_are_immutable_and_conflicts_prevent_profile_write():
    """Scenario: caller mutations cannot change validated shortcuts."""
    # Given: a valid legacy pair.
    original = {"toggleSidebar": ["mod", "b"], "openSettings": [","]}
    shortcuts = KeyboardShortcuts(original)
    repository = AsyncMock()
    # When: the caller introduces a conflict on macOS.
    original["openSettings"] = ["meta", "b"]
    with pytest.raises(InvalidKeyboardShortcuts):
        asyncio.run(
            ProfileModuleImpl(repository).update_profile(1, {"keyboard_shortcuts": original})
        )
    # Then: the prior value stays valid and no write was attempted.
    assert shortcuts.as_dict()["openSettings"] == [","]
    repository.update_profile.assert_not_awaited()


def test_inquiry_validates_before_repository_access():
    """Scenario: creation and replies share normalized message limits."""
    # Given: direct calls into the inquiry module.
    repository = AsyncMock()
    module = InquiryModuleImpl(repository)
    # When: a subject or message is invalid.
    for subject in ("  ", "a" * 161):
        with pytest.raises(InvalidInquirySubject):
            asyncio.run(module.create(1, "id", subject, "hello"))
    for body in ("  ", "x" * 4001):
        with pytest.raises(InvalidInquiryBody):
            asyncio.run(module.create(1, "id", "subject", body))
        with pytest.raises(InvalidInquiryBody):
            asyncio.run(module.reply(1, 1, "user", "id", body))
    # Then: invalid writes are blocked and valid boundary values are trimmed.
    assert not repository.mock_calls
    assert InquirySubject(" " + "a" * 160).value == "a" * 160
    assert InquiryBody("x" * 4000 + " ").value == "x" * 4000


@pytest.mark.parametrize(
    "address",
    [
        {"country": "K1"},
        {"city": "a" * 101},
        {"line1": "a" * 201},
        {"postal_code": "0" * 21},
        {"extra": "field"},
    ],
)
def test_invalid_address_prevents_payment_provider_access(address):
    """Scenario: the billing module enforces the address format without HTTP."""
    # Given: a provider and repository with recorded calls.
    repository, provider = Mock(), Mock()
    module = BillingAccountModuleImpl(repository, repository, provider)
    # When: the caller submits invalid fields.
    with pytest.raises(InvalidAddress):
        asyncio.run(module.update_profile(1, "request", "a@b.com", "Example", address))
    # Then: rejection happens before any external work.
    assert not repository.mock_calls and not provider.mock_calls
    assert Address(country=" KR ", city=" Seoul ") == Address(country="KR", city="Seoul")
