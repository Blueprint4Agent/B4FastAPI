"""Interface-only constructors and automatic runtime resolution."""

import inspect
import subprocess
import sys
from types import ModuleType
from typing import Protocol, get_type_hints

import pytest

from app.infrastructure.object_storage.provider import request_storage
from app.injection import Container, container
from app.modules.auth.credential.interface import CredentialModule
from app.modules.user.account.interface import AccountChangeModule, AccountModule
from app.modules.user.profile_photo.domain.storage import PhotoStorage
from app.routers.v1.auth.login import login
from app.usecases.sign_in.login import Input as LoginInput, Login


class First(Protocol):
    pass


class Second(Protocol):
    pass


class FirstImpl(First):
    def __init__(self, second: Second):
        self.second = second


class Duplicate(First):
    pass


class Circular(Second):
    def __init__(self, first: First):
        self.first = first


def source(*implementations):
    module = ModuleType(__name__)
    for impl in implementations:
        setattr(module, impl.__name__, impl)
    return module


@pytest.mark.parametrize(
    ("implementations", "message"),
    [
        ((FirstImpl,), "Missing provider"),
        ((FirstImpl, Duplicate), "Multiple providers"),
        ((FirstImpl, Circular), "Circular dependency"),
    ],
)
def test_invalid_graph_is_rejected_before_use(implementations, message):
    with pytest.raises(TypeError, match=message):
        Container([source(*implementations)])


def test_interface_import_is_independent_of_adapters():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.credential.module import CredentialModuleImpl
assert not any(name.startswith("app.modules.auth.credential.infrastructure") for name in sys.modules)
assert "app.injection" not in sys.modules
assert "app.config.runtime" not in sys.modules
""",
        ],
        check=True,
    )


def test_login_uses_only_declared_interfaces():
    assert "operation" not in inspect.signature(login).parameters
    assert get_type_hints(inspect.unwrap(login))["operation"] is Login
    assert not hasattr(Login, "error_codes")
    assert list(inspect.signature(LoginInput).parameters) == [
        "email",
        "password",
        "remember_me",
        "ip",
        "user_agent",
    ]
    assert all(Protocol in port.__bases__ for port in get_type_hints(Login.__init__).values())
    operation = container().resolve(Login)
    assert operation._credential is container().resolve(CredentialModule)
    assert container().resolve(AccountModule) is not container().resolve(AccountChangeModule)


def test_list_users_resolves_the_directory_query():
    from app.queries.user.directory.interface import UserDirectoryQueryRepository
    from app.usecases.user_directory.list_users import ListUsers

    operation = container().resolve(ListUsers)
    assert operation._users is container().resolve(UserDirectoryQueryRepository)


def test_storage_is_not_shared_across_requests():
    for client in (object(), object()):
        token = request_storage.set(client)
        try:
            assert container().resolve(PhotoStorage)._storage.client is client
        finally:
            request_storage.reset(token)


def test_module_constructors_only_require_protocols():
    from importlib import import_module
    from pathlib import Path

    from app import modules

    root = Path(modules.__file__).parent
    files = list(root.rglob("module.py"))
    assert files
    for path in files:
        name = ".".join(path.relative_to(root).with_suffix("").parts)
        _assert_protocol_dependencies(import_module(f"app.modules.{name}"))


def _assert_protocol_dependencies(module):
    for implementation in vars(module).values():
        if not inspect.isclass(implementation) or implementation.__module__ != module.__name__:
            continue
        hints = get_type_hints(implementation.__init__)
        for name, param in inspect.signature(implementation).parameters.items():
            if param.kind not in {param.VAR_POSITIONAL, param.VAR_KEYWORD}:
                assert Protocol in hints[name].__bases__, (implementation, name)


def test_billing_workflows_resolve_separate_contracts():
    from app.modules.billing.account.interface import BillingAccountModule
    from app.modules.billing.catalog.interface import BillingCatalogModule
    from app.modules.billing.checkout.interface import BillingCheckoutModule
    from app.modules.billing.invoice.interface import BillingInvoiceModule
    from app.modules.billing.operations.interface import BillingOperationsModule
    from app.modules.billing.portal.interface import BillingPortalModule
    from app.modules.billing.subscription.interface import BillingSubscriptionModule
    from app.modules.billing.webhook.interface import BillingWebhookModule

    contracts = (
        BillingAccountModule,
        BillingCatalogModule,
        BillingSubscriptionModule,
        BillingCheckoutModule,
        BillingInvoiceModule,
        BillingOperationsModule,
        BillingPortalModule,
        BillingWebhookModule,
    )
    implementations = [container().resolve(contract) for contract in contracts]
    assert len({type(instance) for instance in implementations}) == len(contracts)
    for contract, implementation in zip(contracts, implementations, strict=True):
        assert type(implementation).__bases__ == (contract,)


def test_responsibilities_stay_on_their_own_public_contracts():
    from app.modules.admin.demo.interface import DemoModule
    from app.modules.admin.status.interface import StatusModule
    from app.modules.billing.catalog.interface import BillingCatalogModule
    from app.modules.billing.operations.interface import BillingOperationsModule
    from app.modules.notification.mail.interface import MailModule
    from app.modules.notification.outbox.interface import OutboxModule
    from app.modules.user.directory.interface import DirectoryModule
    from app.modules.user.profile.interface import ProfileModule

    for owner, method, others in (
        (AccountModule, "bootstrap", (ProfileModule, DirectoryModule)),
        (ProfileModule, "update_profile", (AccountModule, DirectoryModule)),
        (DirectoryModule, "set_operator_role", (AccountModule, ProfileModule)),
        (DemoModule, "mask_users", (StatusModule,)),
        (StatusModule, "observe", (DemoModule,)),
        (BillingCatalogModule, "plans", (BillingOperationsModule,)),
        (BillingOperationsModule, "initialize", (BillingCatalogModule,)),
        (MailModule, "request_verification", (OutboxModule,)),
        (OutboxModule, "deliver_pending", (MailModule,)),
    ):
        assert hasattr(owner, method)
        assert callable(getattr(container().resolve(owner), method))
        for other in others:
            assert not hasattr(other, method)
            assert not hasattr(container().resolve(other), method)
