import asyncio
from unittest.mock import AsyncMock, Mock

from app.modules.api_key.domain.entity import NewAPIKey
from app.modules.api_key.domain.key_generator import APIKeyGenerator
from app.modules.api_key.domain.key_hasher import APIKeyHasher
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
    assert key.key_prefix == "sk_live_abcd"
    assert key.key_hash == "stored-digest"
    assert raw not in repr(key) and key.key_hash not in repr(key)


def test_authentication_hashes_the_supplied_key_without_generating_one():
    repository = AsyncMock(spec=APIKeyRepository)
    repository.record_use.return_value = 42
    generator = Mock(spec=APIKeyGenerator)
    hasher = Mock(spec=APIKeyHasher)
    hasher.digest.return_value = "stored-digest"
    module = APIKeyModuleImpl(repository, generator, hasher)

    assert asyncio.run(module.authenticate(" sk_live_existing ")) == 42

    generator.generate.assert_not_called()
    hasher.digest.assert_called_once_with("sk_live_existing")
    repository.record_use.assert_awaited_once()
    assert repository.record_use.await_args.args[0] == "stored-digest"
