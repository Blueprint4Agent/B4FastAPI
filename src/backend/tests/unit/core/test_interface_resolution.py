"""Interface-only constructors and automatic runtime resolution."""

import inspect
import subprocess
import sys
from types import ModuleType
from typing import Protocol, get_type_hints

import pytest

from app.infrastructure.object_storage.provider import request_storage
from app.injection import Container, container
from app.modules.credential.interface import CredentialModule
from app.modules.profile_photo.domain.storage import PhotoStorage
from app.modules.user.interface import UserChangeModule, UserModule
from app.routers.v1.sign_in import login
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
from app.modules.credential.interface import CredentialModule
from app.modules.credential.module import CredentialModuleImpl
assert not any(name.startswith("app.modules.credential.infrastructure") for name in sys.modules)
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
    assert container().resolve(UserModule) is not container().resolve(UserChangeModule)


def test_storage_is_not_shared_across_requests():
    for client in (object(), object()):
        token = request_storage.set(client)
        try:
            assert container().resolve(PhotoStorage)._storage.client is client
        finally:
            request_storage.reset(token)


def test_module_constructors_only_require_protocols():
    from importlib import import_module
    from pkgutil import iter_modules

    from app import modules

    for item in iter_modules(modules.__path__, "app.modules."):
        if not item.ispkg:
            continue
        module = import_module(f"{item.name}.module")
        sources = [module]
        if hasattr(module, "__path__"):
            sources = [
                import_module(part.name)
                for part in iter_modules(module.__path__, module.__name__ + ".")
            ]
        for source in sources:
            _assert_protocol_dependencies(source)


def _assert_protocol_dependencies(module):
    for implementation in vars(module).values():
        if not inspect.isclass(implementation) or implementation.__module__ != module.__name__:
            continue
        hints = get_type_hints(implementation.__init__)
        for name, param in inspect.signature(implementation).parameters.items():
            if param.kind not in {param.VAR_POSITIONAL, param.VAR_KEYWORD}:
                assert Protocol in hints[name].__bases__, (implementation, name)


def test_billing_workflows_resolve_separate_contracts():
    from app.modules.billing import interface

    contracts = (
        interface.BillingAccountModule,
        interface.BillingCatalogModule,
        interface.BillingSubscriptionModule,
        interface.BillingCheckoutModule,
        interface.BillingInvoiceModule,
        interface.BillingPortalModule,
        interface.BillingWebhookModule,
    )
    implementations = [container().resolve(contract) for contract in contracts]
    assert len({type(instance) for instance in implementations}) == len(contracts)
    for contract, implementation in zip(contracts, implementations, strict=True):
        assert contract in type(implementation).__bases__
