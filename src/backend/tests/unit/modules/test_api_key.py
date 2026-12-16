import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from app.modules.api_key.domain.entity import NewAPIKey
from app.modules.api_key.domain.key_generator import APIKeyGenerator
from app.modules.api_key.domain.key_hasher import APIKeyHasher
from app.modules.api_key.domain.name import APIKeyName
from app.modules.api_key.exceptions import InvalidAPIKeyName
from app.modules.api_key.module import APIKeyModuleImpl
from app.modules.api_key.repository import APIKeyRepository


def test_issue_hashes_the_complete_key_and_keeps_only_public_prefix():
    generator = Mock(spec=APIKeyGenerator)
    generator.generate.return_value = "abcd-example"
    hasher = Mock(spec=APIKeyHasher)
    hasher.digest.return_value = "stored-digest"

    raw, key = NewAPIKey.issue(1, " demo ", None, generator, hasher)

    generator.generate.assert_called_once_with(32)
    assert raw == "sk_live_abcd-example"
    hasher.digest.assert_called_once_with(raw)
    assert key.name == APIKeyName("demo")
    assert key.key_prefix == "sk_live_abcd"
    assert key.key_hash == "stored-digest"
    assert raw not in repr(key) and key.key_hash not in repr(key)


@pytest.mark.parametrize("name", ["", "  ", "\t\n", "x" * 101, None])
def test_invalid_name_stops_key_creation(name):
    """Scenario: invalid labels cannot reach key generation or persistence."""
    # Given: a module called without an HTTP form.
    repository = AsyncMock(spec=APIKeyRepository)
    generator = Mock(spec=APIKeyGenerator)
    hasher = Mock(spec=APIKeyHasher)
    module = APIKeyModuleImpl(repository, generator, hasher, AsyncMock())
    # When: the caller supplies an invalid name.
    with pytest.raises(InvalidAPIKeyName):
        asyncio.run(module.create(1, name, None))
    # Then: no secret was generated or stored.
    generator.generate.assert_not_called()
    hasher.digest.assert_not_called()
    repository.add.assert_not_called()


@pytest.mark.parametrize("value", ["x", "x" * 100, "CI  / QA #1"])
def test_key_name_only_trims_outer_whitespace(value):
    """Scenario: single characters, punctuation and internal spacing remain valid."""
    # Given / When / Then: length is applied to the trimmed value.
    assert APIKeyName(f" {value} ").value == value


def test_authentication_hashes_the_supplied_key_without_generating_one():
    repository = AsyncMock(spec=APIKeyRepository)
    repository.record_use.return_value = 42
    generator = Mock(spec=APIKeyGenerator)
    hasher = Mock(spec=APIKeyHasher)
    hasher.digest.return_value = "stored-digest"
    module = APIKeyModuleImpl(repository, generator, hasher, AsyncMock())

    assert asyncio.run(module.authenticate(" sk_live_existing ")) == 42

    generator.generate.assert_not_called()
    hasher.digest.assert_called_once_with("sk_live_existing")
    repository.record_use.assert_awaited_once()
    assert repository.record_use.await_args.args[0] == "stored-digest"
