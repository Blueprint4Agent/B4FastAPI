"""Resolve declared contracts at application entry points, outside domain code."""

import inspect
from collections.abc import Callable, Iterable
from functools import cache, partial, wraps
from importlib import import_module
from importlib.util import find_spec
from pkgutil import iter_modules
from types import ModuleType
from typing import Protocol, TypeVar, get_type_hints

from app.common.exceptions import DomainError
from app.common.transaction import Transactions
from app.common.usecase import BaseUseCase

T = TypeVar("T")


def _sources() -> Iterable[ModuleType]:
    # Only application-owned module and adapter files participate in discovery.
    for owner in iter_modules(import_module("app.modules").__path__, "app.modules."):
        if not owner.ispkg:
            continue
        for part in iter_modules(import_module(owner.name).__path__, owner.name + "."):
            if part.name == owner.name + ".module":
                if part.ispkg:
                    yield from _files(part.name)
                else:
                    yield import_module(part.name)
            if part.name == owner.name + ".infrastructure":
                yield from _files(part.name)
    for package in iter_modules(
        import_module("app.infrastructure").__path__, "app.infrastructure."
    ):
        if package.ispkg:
            name = package.name + ".provider"
            if find_spec(name) is not None:
                yield import_module(name)


def _files(package: str) -> Iterable[ModuleType]:
    for item in iter_modules(import_module(package).__path__, package + "."):
        if not item.ispkg and not item.name.endswith(".schema"):
            yield import_module(item.name)


class Container:
    def __init__(self, sources: Iterable[ModuleType]):
        self._factories: dict[type, Callable] = {}
        self._providers: dict[type, Callable] = {}
        for source in sources:
            for name, value in vars(source).items():
                if getattr(value, "__module__", None) != source.__name__:
                    continue
                if inspect.isclass(value):
                    for base in value.__bases__:
                        if Protocol in base.__bases__:
                            self._register(base, value)
                elif name.startswith("provide_") and callable(value):
                    contract = get_type_hints(inspect.unwrap(value)).get("return")
                    if contract is None or inspect.signature(value).parameters:
                        raise TypeError(
                            f"Expected a typed, zero-argument resource provider: {name}"
                        )
                    self._register(contract, value)

        # Validate the graph without opening a session or reading request-local storage.
        for contract in self._providers:
            self._factory(contract, ())

    def _register(self, contract: type, provider: Callable) -> None:
        if contract in self._providers:
            raise TypeError(f"Multiple providers for {contract}")
        self._providers[contract] = provider

    def resolve(self, contract: type[T]) -> T:
        return self._factory(contract, ())()

    def _factory(self, contract: type, path: tuple) -> Callable:
        if contract in self._factories:
            return self._factories[contract]
        if contract in path:
            raise TypeError(f"Circular dependency: {(*path, contract)}")
        provider = self._providers.get(contract)
        if provider is None:
            if not inspect.isclass(contract) or not issubclass(contract, BaseUseCase):
                raise TypeError(f"Missing provider for {contract} required by {path}")
            provider = contract
        if not inspect.isclass(provider):
            return provider

        hints = get_type_hints(provider.__init__)
        dependencies = {}
        for key, param in inspect.signature(provider).parameters.items():
            if (
                param.kind in {param.VAR_POSITIONAL, param.VAR_KEYWORD}
                or param.default is not param.empty
            ):
                continue
            if key not in hints:
                raise TypeError(f"Missing contract on {provider.__name__}.{key}")
            dependencies[key] = self._factory(hints[key], (*path, contract))

        def build():
            return provider(**{name: create() for name, create in dependencies.items()})

        # A module can be shared only if every dependency has process lifetime.
        shared = not issubclass(provider, BaseUseCase) and all(
            hasattr(create, "cache_info") for create in dependencies.values()
        )
        factory = cache(build) if shared else build
        self._factories[contract] = factory
        return factory


@cache
def container() -> Container:
    return Container(_sources())


def inject(function):
    """Resolve declared keyword-only contracts without exposing them to HTTP."""
    signature = inspect.signature(function)
    parameters = signature.parameters
    hints = get_type_hints(function)
    required = {}
    for name, param in parameters.items():
        contract = hints.get(name)
        if param.kind != inspect.Parameter.KEYWORD_ONLY or not inspect.isclass(contract):
            continue
        if Protocol in contract.__bases__ or issubclass(contract, BaseUseCase):
            required[name] = contract

    def supply(kwargs):
        for name, contract in required.items():
            if name not in kwargs:
                kwargs[name] = container().resolve(contract)
        return kwargs

    public = signature.replace(
        parameters=[param for name, param in parameters.items() if name not in required]
    )
    if inspect.iscoroutinefunction(function):

        @wraps(function)
        async def run_async(*args, **kwargs):
            return await function(*args, **supply(kwargs))

        run_async.__signature__ = public
        return run_async

    @wraps(function)
    def run(*args, **kwargs):
        return function(*args, **supply(kwargs))

    run.__signature__ = public
    return run


def transactional(method=None, *, integrity_error: type[DomainError] | None = None):
    """Run execute in a fresh transaction and invoke its hook only after commit."""
    if method is None:
        return partial(transactional, integrity_error=integrity_error)

    @wraps(method)
    async def run(self, data):
        early = self.before_execute(data)
        if early is not None:
            return early
        transactions = container().resolve(Transactions)
        async with transactions.scope(integrity_error=integrity_error):
            result = await method(self, data)
        await self.after_commit(data, result)
        return result

    return run
