import asyncio
from unittest.mock import AsyncMock

import pytest

from app.injection import container
from app.modules.auth.authorization.exceptions import InsufficientRole
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.authorization.module import AuthorizationModuleImpl
from app.modules.auth.identity.module import IdentityModuleImpl
from app.modules.auth.identity.repository import IdentityRepository
from app.usecases.request_access.authorize_account import AuthorizeAccount, Input, Output


def test_only_production_requires_bootstrap_check(monkeypatch):
    from app.config.runtime import application_config

    monkeypatch.setattr(application_config, "APP_MODE", "development")
    assert not container().resolve(AccessSettings).requires_bootstrap_check
    monkeypatch.setattr(application_config, "APP_MODE", "production")
    assert container().resolve(AccessSettings).requires_bootstrap_check


@pytest.mark.parametrize("is_bootstrap", [False, True])
def test_account_access_uses_bootstrap_identity(is_bootstrap):
    repository = AsyncMock(spec=IdentityRepository)
    repository.has_provider.return_value = is_bootstrap
    operation = AuthorizeAccount(IdentityModuleImpl(repository), AuthorizationModuleImpl())
    if is_bootstrap:
        with pytest.raises(InsufficientRole) as error:
            asyncio.run(operation.execute(Input(user_id=17)))
        assert error.value.details is None
    else:
        assert asyncio.run(operation.execute(Input(user_id=17))) == Output()
    repository.has_provider.assert_awaited_once_with(17, "bootstrap")
