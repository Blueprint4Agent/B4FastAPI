import asyncio
from unittest.mock import AsyncMock

import pytest

from app.modules.authorization.exceptions import InsufficientRole
from app.modules.authorization.module import AuthorizationModuleImpl
from app.modules.identity.module import IdentityModuleImpl
from app.modules.identity.repository import IdentityRepository
from app.usecases.authorize_account import AuthorizeAccount, Input, Output


def test_only_production_requires_bootstrap_check():
    authorization = AuthorizationModuleImpl()
    assert not authorization.requires_bootstrap_check("development")
    assert authorization.requires_bootstrap_check("production")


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
