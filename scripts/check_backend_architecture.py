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
    "app.common.providers.database",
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
    "profile_photo": {
        "app.models.profile_photo.PhotoPersistenceError", "app.models.profile_photo.ProfilePhotos",
        "app.core.observability.logging.get_logger",
        "app.infrastructure.object_storage.base.ObjectStorage", "app.infrastructure.object_storage.base.StorageError",
        "app.infrastructure.object_storage.base.StorageErrorCode", "app.core.error.AuthErrorCode",
        "app.core.error.AuthException",
    },
    "user": {"app.models.user.User"},
    "credential": {"app.models.user.Credential"},
    "identity": {"app.models.user.AuthIdentity"},
    "notification": {
        "app.infrastructure.redis.interface.HashWriter",
        "app.infrastructure.mail.interface.MailMessage",
        "app.infrastructure.mail.interface.MailTransport",
        "app.infrastructure.celery.interface.TaskPublisher",
        "app.core.observability.logging.get_logger",
        "app.core.observability.logging.mask_email",
    },
}


SESSION_WORKFLOWS = {"sign_in", "oauth", "session"}
ACCOUNT_ROUTES = SESSION_WORKFLOWS | {
    "admin", "registration", "my_account", "account_recovery", "user_directory", "developer_access", "inbox", "inquiry", "billing_catalog", "billing_account", "billing_subscription", "billing_invoices", "billing_portal", "billing_webhook",
}

# Public packages assemble operations from shared ports. Leaf use cases stay injectable.
WORKFLOW_BINDINGS = {
    "access": "access_policy accounts attempt_budget authorization bootstrap_profile credentials identities keys users users_for_change",
    "admin": "admin_module", "billing": "billing", "database": "transactions",
    "notifications": "code_window notifications verification",
    "inbox": "inbox welcome_message",
    "inquiry": "inquiries",
    "oauth": "callback_destination enabled_providers oauth provider_names require_provider",
    "session": "session tokens cleanup_deleted_tokens", "web": "public_paths",
    "profile": "profile_photos", "usecase": "errors", "failures": "operation_failure",
    "events": "APIKeyRealtimeEventType publish_key",
}
def binding_module(source: str) -> str:
    return {
        "database": "app.common.providers.database",
        "usecase": "app.common.usecase",
        "failures": "app.core.error.failures",
    }.get(source, f"app.bindings.{source}")


WORKFLOW_IMPORTS = {
    f"{binding_module(source)}.{name}"
    for source, names in WORKFLOW_BINDINGS.items() for name in names.split()
} | {
    "app.modules.user.exceptions.OAuthSignupFailed", "app.modules.user.exceptions.InvalidRegistration",
    "app.modules.api_key.exceptions.KeyCreationFailed",
    "app.modules.user.exceptions.AccountDeletionFailed", "app.modules.user.exceptions.DeletionCodeSendFailed",
    "app.modules.user.exceptions.PasswordChangeFailed", "app.modules.user.exceptions.PasswordCodeSendFailed",
}


def modular_import_allowed(module: str, target: str) -> bool:
    if within(target, "stripe"):
        return within(module, "app.modules.billing.infrastructure")
    parts = module.split(".")
    dependency = target.split(".")
    standard = dependency[0] in sys.stdlib_module_names and dependency[0] not in DB_MODULES
    if within(target,"app.services"):
        return False
    if module == "app.modules.admin.infrastructure.status" and target in {
        "app.common.providers.database.get_engine", "app.common.providers.mail.mail_transport",
        "app.common.providers.redis.cache_connection", "app.common.providers.storage.storage_connection",
        "app.common.providers.storage.request_storage", "app.core.observability.health.check_dependencies",
        "app.core.observability.integration_health.INTEGRATION_HEALTH",
        "app.core.observability.startup_checks.STARTUP_CHECKS", "app.core.observability.startup_checks.StartupCheck",
    }:
        return True
    if module == "app.bootstrap.lifespan" and any(
        within(target, path) for path in (
            "app.bindings.billing", "app.modules.billing", "app.services.billing",
            "app.config.runtime.billing_config",
        )
    ):
        return False
    if module == "app.modules.billing.infrastructure.provider" and target == "app.core.observability.logging.get_logger":
        return True
    if module == "app.usecases.admin" and target in {
        "app.usecases.integration_health.check_billing_connection",
        "app.modules.admin.exceptions.StatusFailed", "app.modules.admin.exceptions.DemoFailed",
    }:
        return True
    if module == "app.usecases.integration_health":
        return within(target, module) or target == "app.bindings.billing.billing"
    if module == "app.core.celery.billing":
        return standard or target in {
            "app.common.providers.database.dispose_db", "app.core.celery.app.celery_app",
            "app.core.observability.logging.get_logger",
            "app.usecases.billing_subscription.reconcile_subscriptions",
        }
    if module == "app.deps" or (module.startswith("app.routers.v1.") and parts[3] in ACCOUNT_ROUTES):
        workflow = "request_access" if module == "app.deps" else parts[3]
        if within(target, "app.usecases.contracts"):
            return len(dependency) == 5 and dependency[3] in {"account", workflow}
        if within(target, "app.usecases"):
            return target == f"app.usecases.{workflow}"
        if workflow in {"inquiry", "admin"} and target == "app.deps.get_current_admin_user":
            return True
        if standard or within(target, "fastapi"):
            return True
        return target in {
            "app.bindings.web.client_ip", "app.core.observability.logging.get_logger",
            "app.core.observability.service.observe_service", "app.routers.error_contracts.AccountRoute",
            "app.routers.error_contracts.errors_from", "app.routers.account_http.preferred_language",
            "app.routers.account_http.REFRESH_COOKIE_HEADERS", "app.routers.account_http.email_language", "app.utils.cookies.get_refresh_cookie_value",
            "app.utils.cookies.set_refresh_cookies", "app.utils.cookies.clear_refresh_cookies",
            "app.deps.get_current_user", "app.deps.get_current_directory_user",
            "app.deps.get_current_session_user",
        } or within(target, "app.routers.list_query")
    if module == "app.usecases.events":
        return standard or target in {
            "app.bindings.events.stream_user_events", "app.usecases.contracts.account.UserResponse",
        }
    if module=="app.usecases.contracts.principal":
        return standard or target in {"app.common.usecase.BaseOutput", "app.modules.user.interface.UserInfo"}
    if within(module, "app.usecases.contracts"):
        return standard or within(target,"pydantic") or within(target,"app.usecases.contracts") or target in {
            "app.common.pagination.PageResponse", "app.usecases.contracts.profile_location.LOCATION_CODES",
            "app.modules.user.domain.policy.UserPolicy", "app.modules.credential.domain.policy.CredentialPolicy",
        }
    if within(module, "app.usecases"):
        if module == "app.usecases.notifications":
            return standard or within(target, module) or target == "app.bindings.notifications.notifications"
        if len(parts) == 3 and parts[2] in SESSION_WORKFLOWS:
            return within(target, module)
        if len(parts) == 4 and parts[2] in SESSION_WORKFLOWS:
            if target == "app.common.usecase.errors" or within(target, f"app.usecases.contracts.{parts[2]}"):
                return True
        if len(parts) == 3 and parts[2] in ACCOUNT_ROUTES | {"request_access", "startup"}:
            if within(target,"app.usecases.contracts") and len(dependency)==5 and dependency[3] in {"account",parts[2]}:
                return True
            if within(target, module) or target in WORKFLOW_IMPORTS:
                return True
        if within(module, "app.usecases.billing_invoices") and target in {
            "app.modules.billing.interface.InvoiceDetail", "app.modules.billing.interface.InvoicePage",
        }:
            return True
        if module == "app.usecases.billing_portal.create_portal_session" and target == "app.modules.billing.interface.HostedSetup":
            return True
        if within(module, "app.usecases.billing_subscription") and target in {
            "app.modules.billing.interface.HostedSetup", "app.modules.billing.interface.CheckoutStatus",
            "app.modules.billing.interface.SubscriptionInfo",
        }:
            return True
        if within(module, "app.usecases.billing_account") and target in {
            "app.modules.billing.interface.HostedSetup", "app.modules.billing.interface.HostedStatus",
            "app.modules.billing.interface.CardSetup", "app.modules.billing.interface.CardStatus",
            "app.modules.billing.interface.MethodPage", "app.modules.billing.interface.Profile",
        }:
            return True
        if module == "app.usecases.billing_catalog.config" and target == "app.modules.billing.interface.BillingSettings":
            return True
        if module == "app.usecases.billing_catalog.plans" and target == "app.modules.billing.interface.PlanCatalog":
            return True
        if within(module, "app.usecases.inquiry") and target in {
            "app.modules.inquiry.interface.InquiryChange", "app.usecases.inquiry.workflow.Output",
            "app.usecases.inquiry.workflow.InquiryWrite", "app.usecases.inquiry.workflow.with_requesters",
        }:
            return True
        if within(module, "app.usecases.inbox") and target in {
            "app.modules.inbox.interface.InboxItemInfo", "app.modules.inbox.interface.InboxSummaryInfo",
        }:
            return True
        # Only public, immutable result types used in these operations may cross the boundary.
        if module in {"app.usecases.request_access.authenticate_api_key","app.usecases.request_access.authenticate_user","app.usecases.sign_in.login"} and target=="app.usecases.contracts.principal.Principal":
            return True
        if module in {
            "app.usecases.developer_access.create_api_key", "app.usecases.developer_access.list_api_keys",
            "app.usecases.developer_access.update_api_key_status", "app.usecases.developer_access.delete_api_key",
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
    if owner == "notification" and dependency[0] in {"smtplib", "celery", "redis"}:
        return False
    if standard:
        return True
    if layer == "exceptions":
        return target == "app.common.exceptions.DomainError"
    if module in {"app.modules.notification.infrastructure.schema", "app.modules.inbox.infrastructure.schema", "app.modules.inquiry.infrastructure.schema", "app.modules.billing.infrastructure.schema"} and target == "app.infrastructure.database.base.Base":
        return True
    if module == "app.modules.user.infrastructure.accounts" and target in {
        "app.models.user.Users",
        "app.core.error.AuthException",
    }:
        return True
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


# A top-level action may compose its own ports. The injected use case class
# in the same file must not read them as globals.
ACTION_PORTS = {
    "sign_in.login": {"access", "database", "session"},
    "oauth.start_login": {"oauth"},
    "oauth.complete_login": {"inbox", "oauth", "access", "database", "notifications", "session"},
    "oauth.list_providers": {"oauth"},
    "session.refresh_token": {"access", "database", "session"},
    "session.logout": {"session"},
    "session.bootstrap_csrf": {"access", "session"},
}


def action_port_allowed(module: str, target: str) -> bool:
    action = module.removeprefix("app.usecases.")
    if target == "app.modules.user.exceptions.OAuthSignupFailed":
        return action == "oauth.complete_login"
    return target in WORKFLOW_IMPORTS and any(
        within(target, binding_module(source)) for source in ACTION_PORTS.get(action, ())
    )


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
        if not (within(module, "app.models") or within(module, "app.usecases.contracts") or module == "app.common.pagination"):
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
            "app.config.application", "app.config.runtime",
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
        if module in {f"app.usecases.{name}" for name in SESSION_WORKFLOWS}:
            for node in tree.body:
                if not (isinstance(node, ast.ImportFrom) or (
                    isinstance(node, ast.Assign) and all(
                        isinstance(name, ast.Name) and name.id == "__all__" for name in node.targets
                    ) and isinstance(node.value, (ast.List, ast.Tuple))
                    and all(isinstance(item, ast.Constant) for item in node.value.elts)
                )):
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: only re-export public actions and inputs")
        for node, target, local, direct in refs:
            reason = None
            if within(module, "app.common") and not within(module, "app.common.providers") and target.startswith("app.") and (
                not within(target, "app.common") or within(target, "app.common.providers")
            ):
                reason = "common contracts must stay independent of wiring and adapters"
            if within(module, "app.common.providers") and within(target, "app.modules"):
                reason = "assemble domain modules in bindings"
            if within(module, "app.infrastructure") and target.startswith("app.") and not (
                within(target, "app.infrastructure") or any(
                    within(target, prefix) for prefix in (
                        "app.common.exceptions", "app.common.transaction", "app.common.usecase"
                    )
                )
            ):
                reason = "shared infrastructure must be independent of domains and application wiring"
            if restricted and (within(target, "app.config") or (
                ".infrastructure." in target and "config" in target.split(".") and ".infrastructure." not in module
            )):
                reason = "inject policies or adapters instead of importing configuration"
            if action_port_allowed(module, target):
                for cls in (item for item in tree.body if isinstance(item, ast.ClassDef)):
                    for method in cls.body:
                        if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if any(arg.arg == local for arg in method.args.args):
                                continue
                            if any(isinstance(ref, ast.Name) and ref.id == local for ref in ast.walk(method)):
                                reason = "inject module contracts into use case classes"
            elif not modular_import_allowed(module, target):
                reason = "use public module contracts and keep adapters isolated"

            if lower and any(
                within(target, prefix) for prefix in ("app.routers", "app.main")
            ):
                reason = "lower layers must not depend on routers or app.main"
            if router and within(target, "app.infrastructure"):
                reason = "routers must not import infrastructure directly"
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
        if router or lower or module == "app.deps":
            for node in ast.walk(tree):
                workflow_route = module.startswith("app.routers.v1.") and module.split(".")[3] in ACCOUNT_ROUTES
                if workflow_route and isinstance(node, ast.Attribute) and node.attr == "state":
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: route must not read infrastructure from app state")
                if (workflow_route or module == "app.deps" or (within(module, "app.usecases") and not within(module, "app.usecases.contracts"))) and isinstance(node, (ast.Try, ast.TryStar, ast.Raise)):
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
