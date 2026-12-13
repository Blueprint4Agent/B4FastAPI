#!/usr/bin/env python3
"""Check explicit Python import boundaries without importing application code."""

import ast
from importlib.util import resolve_name
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src/backend/app"
DB_MODULES = (
    "app.core.db",
    "app.infrastructure.database",
    "app.common.database",
    "sqlalchemy",
    "sqlite3",
    "aiosqlite",
    "asyncpg",
    "psycopg",
    "psycopg2",
    "databases",
)
SCHEMA_BASES = {"pydantic.BaseModel", "enum.Enum", "enum.StrEnum", "enum.IntEnum"}


def within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


def imports(tree: ast.AST, module: str, package: bool):
    """Yield both the imported module/member and its local binding."""
    parent = module if package else module.rpartition(".")[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node, alias.name, alias.asname or alias.name.split(".")[0], True
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                base = resolve_name("." * node.level + base, parent)
            for alias in node.names:
                yield node, f"{base}.{alias.name}", alias.asname or alias.name, False


def qualified(node: ast.expr, bindings: dict[str, str]) -> str:
    if isinstance(node, ast.Subscript):
        return qualified(node.value, bindings)
    if isinstance(node, ast.Name):
        return bindings.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        return qualified(node.value, bindings) + "." + node.attr
    return ""


# The phased migration reuses only the exact legacy row belonging to each adapter.
ADAPTER_IMPORTS = {
    "api_key": {"app.models.api_key.APIKey"},
    "billing": {"app.models.billing.BillingCheckout"},
    "user": {"app.models.user.User"},
    "credential": {"app.models.user.Credential"},
    "identity": {"app.models.user.AuthIdentity"},
    "inbox": {"app.models.inbox.InboxNotification"},
    "notification": {"app.models.notification.Notification", "app.core.mail.queue.MailQueueService", "app.core.mail.queue.MAIL_QUEUE_SERVICE"},
}


def modular_import_allowed(module: str, target: str) -> bool:
    parts = module.split(".")
    dependency = target.split(".")
    standard = dependency[0] in sys.stdlib_module_names and dependency[0] not in DB_MODULES
    if within(module, "app.usecases"):
        # Only public, immutable result types used in these operations may cross the boundary.
        if module == "app.usecases.authenticate_api_key" and target == "app.modules.user.interface.UserInfo":
            return True
        if module in {
            "app.usecases.create_api_key", "app.usecases.list_api_keys",
            "app.usecases.update_api_key_status", "app.usecases.delete_api_key",
        } and target == "app.modules.api_key.interface.APIKeyInfo":
            return True
        return standard or target in {
            "app.common.usecase.BaseInput", "app.common.usecase.BaseOutput",
            "app.common.usecase.BaseUseCase", "app.common.transaction.transactional",
        } or (
            len(dependency) == 5 and dependency[:2] == ["app", "modules"]
            and dependency[3] == "interface" and dependency[4].endswith("Module")
        )
    if not within(module, "app.modules"):
        return True
    if len(parts) < 4:
        return False
    owner, layer = parts[2:4]
    if standard:
        return True
    if layer == "exceptions":
        return target == "app.common.exceptions.DomainError"
    if layer == "infrastructure" and dependency[0] != "app":
        return True
    if layer == "infrastructure" and target in ADAPTER_IMPORTS.get(owner, set()):
        return True
    if len(dependency) < 5 or dependency[:3] != parts[:3]:
        return False
    return dependency[3] in {
        "module": {"interface", "repository", "domain", "exceptions"},
        "interface": set(),
        "repository": {"domain", "exceptions"},
        "domain": {"domain", "exceptions"},
        "infrastructure": {"repository", "domain", "exceptions", "infrastructure"},
    }.get(layer, set())


def main() -> int:
    files = {}
    for path in sorted(APP.rglob("*.py")):
        parts = list(path.relative_to(APP.parent).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        module = ".".join(parts)
        tree = ast.parse(path.read_text(), filename=str(path))
        refs = list(imports(tree, module, path.name == "__init__.py"))
        files[path] = (module, tree, refs)

    # Models currently contain both Pydantic schemas and persistence code. Permit
    # only classes whose inheritance resolves to Pydantic/Enum (including subclasses).
    schemas = set(SCHEMA_BASES)
    classes = {}
    for module, tree, refs in files.values():
        if not within(module, "app.models"):
            continue
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                bindings[node.name] = f"{module}.{node.name}"
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes[f"{module}.{node.name}"] = [
                    qualified(base, bindings) for base in node.bases
                ]
    while True:
        discovered = {
            name
            for name, bases in classes.items()
            if any(base in schemas for base in bases)
            and all(base in schemas or base == "typing.Generic" for base in bases)
        }
        if discovered <= schemas:
            break
        schemas |= discovered

    errors = []
    for path, (module, tree, refs) in files.items():
        router = within(module, "app.routers")
        lower = any(
            within(module, f"app.{layer}")
            for layer in ("core", "models", "services", "utils", "modules", "usecases")
        )
        config_owner = module in {
            "app.common.config.application", "app.common.config.runtime",
            "app.manage_user_role",  # EMAIL and ROLE are CLI inputs.
        } or (".infrastructure." in module and module.endswith(".config"))
        restricted = module == "app.deps" or any(
            within(module, "app." + layer)
            for layer in ("services", "routers", "models", "utils", "usecases", "modules")
        )
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        if not config_owner:
            for node in ast.walk(tree):
                if isinstance(node, (ast.Attribute, ast.Name)) and qualified(node, bindings) in {
                    "os.getenv", "os.environ", "os.environb", "os.getenvb",
                    "dotenv.load_dotenv", "dotenv.dotenv_values", "pydantic_settings.BaseSettings",
                }:
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: read environment only in configuration")
        for node, target, _, direct in refs:
            reason = None
            if within(module, "app.infrastructure") and target.startswith("app.") and not (
                within(target, "app.infrastructure") or any(
                    within(target, prefix) for prefix in (
                        "app.common.exceptions", "app.common.transaction", "app.common.usecase"
                    )
                )
            ):
                reason = "shared infrastructure must be independent of domains and application wiring"
            if restricted and (within(target, "app.common.config") or (
                ".infrastructure." in target and "config" in target.split(".") and ".infrastructure." not in module
            )):
                reason = "inject policies or adapters instead of importing configuration"
            if not modular_import_allowed(module, target):
                reason = "use public module contracts and keep adapters isolated"

            if lower and any(
                within(target, prefix) for prefix in ("app.routers", "app.main")
            ):
                reason = "lower layers must not depend on routers or app.main"
            if router and any(within(target, prefix) for prefix in DB_MODULES):
                reason = "routers must delegate database work to services"
            if (
                router
                and within(target, "app.models")
                and (direct or target not in schemas)
            ):
                reason = "routers may import model schemas/enums only, not ORM/repositories/modules"
            if reason:
                errors.append(
                    f"{path.relative_to(ROOT)}:{node.lineno}: {reason} ({target})"
                )
        # Dynamic imports hide dependencies from this static contract.
        if router or lower:
            for node in ast.walk(tree):
                if within(module, "app.usecases") and isinstance(node, (ast.Try, ast.TryStar, ast.Raise)):
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: modules own domain errors")
                if isinstance(node, ast.Call) and qualified(node.func, bindings) in {
                    "__import__",
                    "builtins.__import__",
                    "importlib.import_module",
                }:
                    errors.append(
                        f"{path.relative_to(ROOT)}:{node.lineno}: use static imports in layered application code"
                    )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Backend architecture check passed ({len(files)} Python files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
