import asyncio

import pytest

from app.modules.auth.authorization.exceptions import CredentialOwnerMismatch
from app.modules.auth.authorization.module import AuthorizationModuleImpl
from app.usecases.request_access.verify_credential_owners import (
    Input,
    Output,
    VerifyCredentialOwners,
)


def test_matching_credential_owners_are_accepted():
    operation = VerifyCredentialOwners(AuthorizationModuleImpl())
    assert asyncio.run(operation.execute(Input(token_user_id=1, api_key_user_id=1))) == Output()


def test_mismatched_credential_owners_are_rejected_without_exposing_ids():
    operation = VerifyCredentialOwners(AuthorizationModuleImpl())
    with pytest.raises(CredentialOwnerMismatch) as error:
        asyncio.run(operation.execute(Input(token_user_id=1, api_key_user_id=2)))
    assert error.value.details is None
