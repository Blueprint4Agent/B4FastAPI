import asyncio

import pytest

from app.modules.auth.authorization.exceptions import InsufficientRole
from app.modules.auth.authorization.module import AuthorizationModuleImpl
from app.usecases.request_access.authorize_user import AuthorizeUser, Input, Output


@pytest.mark.parametrize(
    "role,permission",
    [("admin", "admin_access"), ("admin", "directory_read"), ("manager", "directory_read")],
)
def test_authorize_user_grants_permitted_operations(role, permission):
    operation = AuthorizeUser(AuthorizationModuleImpl())
    assert asyncio.run(operation.execute(Input(role, permission))) == Output()


@pytest.mark.parametrize(
    "role,permission,required_roles",
    [
        ("manager", "admin_access", ["admin"]),
        ("user", "admin_access", ["admin"]),
        ("user", "directory_read", ["admin", "manager"]),
        ("unknown", "directory_read", ["admin", "manager"]),
        ("admin", "unknown", []),
    ],
)
def test_authorize_user_denies_other_operations(role, permission, required_roles):
    operation = AuthorizeUser(AuthorizationModuleImpl())
    with pytest.raises(InsufficientRole) as error:
        asyncio.run(operation.execute(Input(role, permission)))
    assert error.value.details == {"required_roles": required_roles, "current_role": role}
