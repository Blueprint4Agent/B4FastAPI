#!/usr/bin/env python3
"""Check explicit Python import boundaries without importing application code."""

import ast
from importlib.util import resolve_name
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src/backend/app"
DB_MODULES = (
    "app.infrastructure.database",
    "sqlalchemy",
    "sqlite3",
    "aiosqlite",
    "asyncpg",
    "psycopg",
    "psycopg2",
    "databases",
)
AUTH_DEPS = "app.http.dependencies.authentication"
SHARED_SCHEMAS = {"app.routers.common.requests", "app.routers.common.responses", "app.routers.common.types"}
SCHEMA_BASES = {"pydantic.BaseModel", "pydantic.RootModel", "enum.Enum", "enum.StrEnum", "enum.IntEnum"}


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


# External ports available to each infrastructure adapter.
ADAPTER_IMPORTS = {
    "profile_photo": {
        "app.infrastructure.object_storage.base.ObjectStorage", "app.infrastructure.object_storage.base.StorageError",
        "app.infrastructure.object_storage.base.StorageErrorCode",
    },
    "notification": {
        "app.infrastructure.redis.interface.HashWriter",
        "app.infrastructure.mail.interface.MailMessage",
        "app.infrastructure.mail.interface.MailTransport",
        "app.infrastructure.celery.interface.TaskPublisher",
    },
}


# URL organization and use-case ownership are independent.
ROUTE_WORKFLOWS = {
    "admin.demo": "admin",
    "admin.status": "admin",
    "api_keys": "developer_access",
    "auth.admin": "user_directory",
    "auth.login": "sign_in",
    "auth.me": "my_account",
    "auth.oauth": "oauth",
    "auth.recovery": "account_recovery",
    "auth.session": "session",
    "auth.signup": "registration",
    "billing.account": "billing_account",
    "billing.catalog": "billing_catalog",
    "billing.invoices": "billing_invoices",
    "billing.portal": "billing_portal",
    "billing.subscription": "billing_subscription",
    "billing.webhook": "billing_webhook",
    "events": "events",
    "inbox": "inbox",
    "inquiries": "inquiry",
}
V1 = "app.routers.v1."


WORKFLOW_IMPORTS = {
    "app.common.exceptions.operation_failure",
    "app.modules.user.account.exceptions.OAuthSignupFailed", "app.modules.user.account.exceptions.InvalidRegistration",
    "app.modules.api_key.exceptions.KeyCreationFailed",
    "app.modules.user.account.exceptions.AccountDeletionFailed", "app.modules.user.account.exceptions.DeletionCodeSendFailed",
    "app.modules.user.account.exceptions.PasswordChangeFailed", "app.modules.user.account.exceptions.PasswordCodeSendFailed",
}


GROUPS = {"admin", "auth", "user", "notification", "billing"}

# Grant schema access to individual read models, never to a whole module group.
QUERY_SCHEMAS = {
    "app.queries.user.directory": {
        "app.modules.user.common.infrastructure.schema.User",
        "app.modules.auth.identity.infrastructure.schema.AuthIdentity",
    },
}
QUERY_SQL = {
    "app.infrastructure.database.interface.CurrentSession",
    "sqlalchemy.select", "sqlalchemy.func", "sqlalchemy.or_", "sqlalchemy.exc.SQLAlchemyError",
}
QUERY_WRITES = {
    "add", "add_all", "merge", "delete", "insert", "update", "flush", "commit",
    "rollback", "begin", "begin_nested", "with_for_update", "exec_driver_sql",
}


def query_import_allowed(module: str, target: str) -> bool:
    parts = module.split(".")
    owner = ".".join(parts[:4])
    layer = ".".join(parts[4:])
    if target.split(".")[0] in {"typing", "datetime", "dataclasses", "collections"}:
        return True
    if layer == "interface":
        return within(target, owner + ".model") or target == "app.common.exceptions.DomainError"
    if layer == "infrastructure.repository":
        return (
            within(target, owner + ".interface") or within(target, owner + ".model")
            or target in QUERY_SQL or target in QUERY_SCHEMAS.get(owner, ())
        )
    return False


def module_depth(parts: list[str]) -> int:
    return 4 if len(parts) > 2 and parts[2] in GROUPS else 3


def modular_import_allowed(module: str, target: str) -> bool:
    if within(module, "app.queries"):
        return query_import_allowed(module, target)
    if within(target, "app.queries"):
        parts = target.split(".")
        return (
            within(module, "app.usecases") and len(module.split(".")) == 4
            and len(parts) == 6 and not parts[-1].startswith("_")
            and (parts[-2] == "model" or (
                parts[-2] == "interface" and parts[-1].endswith(("QueryRepository", "QueryFailed"))
            ))
        )
    if target == "app.common.logging.report_error" and not within(module, "app.infrastructure"):
        return module.startswith("app.modules.") and (
            module.endswith(".module") or ".infrastructure." in module
        ) and not module.endswith(".repository")
    if module.startswith(("app.routers.", "app.usecases.", "app.modules.")) and (
        within(target, "logging") or within(target, "app.common.logging")
    ):
        return False
    if target == "app.injection.transactional":
        return within(module, "app.usecases") and len(module.split(".")) == 4
    if within(target,"app.injection") and target != "app.injection.inject":
        return False
    if within(target, "app.deps"):
        return False
    if within(module, "app.http.dependencies") and within(target, "app.http.responses"):
        return (
            module == "app.http.dependencies.cookies"
            and target == "app.http.responses.cookies.refresh_cookie_names"
        )
    if within(module, "app.http.responses") and within(target, "app.http.dependencies"):
        return False
    if within(module, "app.http") and any(within(target, prefix) for prefix in (
        "app.routers", "app.main", "app.modules", "app.infrastructure", *DB_MODULES,
    )):
        return False
    if within(target, "app.http") and not (
        within(module, "app.http") or within(module, "app.routers") or module == "app.main"
    ):
        return False
    if within(module, "app.routers") and within(target, "app.modules"):
        return False
    if within(target, "stripe"):
        return within(module, "app.modules.billing.common.infrastructure.stripe")
    parts = module.split(".")
    dependency = target.split(".")
    depth = module_depth(parts)
    if within(module, "app.modules"):
        if len(parts) <= depth:
            return False
        if within(target, "app.modules"):
            # The parent groups related responsibilities but grants no sibling access.
            shared = (
                depth == 4 and dependency[:4] == [*parts[:3], "common"]
                and parts[3] not in {"inbox", "profile_photo"}
            )
            if dependency[:depth] != parts[:depth] and not shared:
                return False
            if len(dependency) < depth + 2:
                return False
    standard = dependency[0] in sys.stdlib_module_names and dependency[0] not in DB_MODULES
    if any(within(target, prefix) for prefix in ("app.services", "app.models", "app.bindings", "app.bootstrap", "app.utils", "app.core", "app.common.providers")):
        return False
    if within(target, "app.common.domain.directory"):
        return (within(module, "app.modules") and parts[depth - 1] in {"directory", "identity", "demo"}) or (
            within(module, "app.usecases") and parts[2] in {"admin", "user_directory"}
        )
    if target == "app.common.domain.photo.PhotoReference":
        return (within(module, "app.modules") and parts[depth - 1] in {"account", "profile_photo"}) or module == "app.usecases.my_account.delete_account"
    if module == "app.modules.user.profile.repository" and target in {
        "app.modules.user.profile.interface.ProfileChanges", "app.modules.user.profile.interface.ProfileInfo",
    }:
        return True
    if module == "app.modules.user.directory.repository" and target in {
        "app.modules.user.directory.interface.NotificationRecipient",
    }:
        return True
    if module == "app.modules.notification.common.domain.mail" and target == "app.modules.notification.common.interface.MailJob":
        return True
    if target == "app.modules.admin.common.interface.AdminStatus" and (
        module in {"app.modules.admin.demo.domain.policy", "app.modules.admin.status.domain.policy"} or within(module, "app.usecases.admin")
    ):
        return True
    if module == "app.usecases.my_account.profile" and target in {
        "app.modules.user.profile.interface.ProfileChanges", "app.modules.user.profile.interface.ProfileInfo",
    }:
        return True
    if module == "app.usecases.billing_account.update_profile" and target == "app.modules.billing.account.interface.AddressFields":
        return True
    if target == "app.common.domain.email.Email" and (
        (within(module, "app.usecases") and len(parts) == 4)
        or (within(module, "app.modules") and len(parts) >= 4
            and (parts[depth - 1] == "identity" or parts[2] in {"user", "billing"})
            and parts[depth] in {"interface", "repository", "infrastructure"})
    ):
        return True
    if within(target, "app.usecases.contracts"):
        return False
    if module == "app.modules.api_key.domain.events" and target == "app.modules.api_key.interface.APIKeyInfo":
        return True
    if within(module,"app.usecases"):
        if within(target, "pydantic") or within(target, "app.routers"):
            return False
        if target == "app.injection.inject":
            return len(parts) == 4
        if len(parts) == 4 and (target in WORKFLOW_IMPORTS or within(target, f"app.usecases.{parts[2]}")):
            return True
        if target in {"app.modules.auth.authorization.interface.AccessSettings", "app.modules.auth.oauth.interface.OAuthSettings"}:
            return True
        if target in {
            "app.usecases.events": {"app.common.events.EventStream", "app.common.events.StreamItem"},
            "app.usecases.startup": {"app.common.application.ApplicationInfo"},
        }.get(".".join(parts[:3]), ()):
            return True
    if module == "app.modules.admin.status.module" and target == "app.common.health.StatusProbe":
        return True
    if module == "app.modules.billing.operations.module" and target == "app.common.health.IntegrationMonitor":
        return True
    if within(target, "app.infrastructure") and "provider" in dependency[3:]:
        if not (
            module == "app.main" or within(module, "app.cli") or within(module, "app.workers")
            or (within(module, "app.infrastructure") and module.endswith(".provider"))
        ):
            return False
    if module == "app.main" and any(
        within(target, path) for path in (
            "app.modules.billing", "app.services.billing",
            "app.config.runtime.billing_config",
        )
    ):
        return False
    if within(module, "app.usecases.admin") and target in {
        "app.modules.admin.status.exceptions.StatusFailed", "app.modules.admin.demo.exceptions.DemoFailed",
    }:
        return True
    if module == "app.usecases.health.get_readiness":
        return standard or target == "app.common.health.DependencyProbe"
    if module == "app.workers.billing":
        return standard or target in {
            "app.infrastructure.database.provider.dispose_db", "app.workers.app.celery_app",
            "app.common.logging.get_logger",
            "app.usecases.billing_subscription.reconcile_subscriptions.reconcile_subscriptions",
        }
    if module == AUTH_DEPS:
        return standard or within(target, "fastapi") or target == "app.usecases.request_access.principal.Principal" or (
            within(target, "app.usecases.request_access") and len(dependency) == 5
            and dependency[-1].islower() and not dependency[-1].startswith("_")
        )
    if within(module, "app.routers.common") and within(target, "app.routers.v1"):
        return False
    if module == "app.routers.common.urls":
        return standard or target == "fastapi.Request"
    if module == V1 + "router":
        return target == "fastapi.APIRouter" or (
            target.startswith(V1) and target.removeprefix(V1) in ROUTE_WORKFLOWS
        )
    if module.startswith(V1):
        workflow = ROUTE_WORKFLOWS.get(module.removeprefix(V1))
        if module == V1 + "admin.responses":
            return standard or within(target, "pydantic")
        if not workflow:
            return False
        if target == V1 + "admin.responses.AdminStatusResponse":
            return workflow == "admin"
        if target == "app.injection.inject":
            return True
        if target == "app.routers.common.urls.oauth_callback_uri":
            return workflow == "oauth"
        if target == "app.http.responses.cookies.clear_refresh_cookies":
            return workflow in {"session", "my_account"}
        if target == "app.http.responses.cookies.with_refresh_cookies":
            return workflow in {"sign_in", "session", "oauth"}
        if target == "app.http.responses.cookies.RefreshSession":
            return workflow in {"sign_in", "session"}
        if target == "app.http.responses.cookies.RefreshRedirect":
            return workflow == "oauth"
        if target == "app.http.dependencies.forms.validate_password_form":
            return workflow == "sign_in"
        if within(target, "pydantic") or target in {"app.common.events.RealtimeEvent", "app.http.responses.sse.sse_frames"}:
            return True
        if any(within(target, group) for group in SHARED_SCHEMAS):
            return True
        if within(target, "app.usecases"):
            return (
                len(dependency) == 5 and dependency[2] == workflow
                and (dependency[-1][:1].isupper() or target in {
                    "app.usecases.admin.demo_access.require_demo_enabled",
                    "app.usecases.oauth.complete_login.failure_destination",
                })
            )
        if within(target, AUTH_DEPS):
            return target == f"{AUTH_DEPS}.CurrentUser" or workflow in {
                f"{AUTH_DEPS}.AdminUser": {"inquiry", "admin"},
                f"{AUTH_DEPS}.SessionUser": {"my_account"},
                f"{AUTH_DEPS}.DirectoryUser": {"user_directory"},
            }.get(target, ())
        if standard or within(target, "fastapi"):
            return True
        return target in {
            "app.http.openapi.error_responses",
            "app.http.dependencies.client.CurrentClient", "app.http.dependencies.forms.PasswordForm",
            "app.http.dependencies.cache.no_store", "app.http.dependencies.cookies.CurrentRefreshCookies",
            "app.http.dependencies.language.PreferredLanguage", "app.http.dependencies.language.AppLanguage",
            "app.http.dependencies.language.AcceptLanguage",
            "app.http.responses.cookies.REFRESH_COOKIE_HEADERS",
            "app.http.responses.cookies.REFRESH_COOKIE_NAME", "app.http.responses.cookies.REFRESH_SID_COOKIE_NAME",
        } or within(target, "app.http.dependencies.query") or (
            module.startswith("app.routers.v1.billing.") and within(target, "app.http.dependencies.billing")
        )
    if module == "app.usecases.request_access.principal":
        return standard or target in {"app.common.usecase.BaseOutput", "app.modules.user.account.interface.UserInfo"}
    if within(module, "app.usecases"):
        if len(parts) == 3:
            return within(target, module)
        if within(module, "app.usecases.billing_invoices") and target in {
            "app.modules.billing.invoice.interface.InvoiceDetail", "app.modules.billing.invoice.interface.InvoicePage",
        }:
            return True
        if module in {"app.usecases.billing_portal", "app.usecases.billing_portal.create_portal_session"} and target == "app.modules.billing.common.interface.HostedSetup":
            return True
        if within(module, "app.usecases.billing_subscription") and target in {
            "app.modules.billing.common.interface.HostedSetup", "app.modules.billing.checkout.interface.CheckoutStatus",
            "app.modules.billing.subscription.interface.SubscriptionInfo",
        }:
            return True
        if within(module, "app.usecases.billing_account") and target in {
            "app.modules.billing.common.interface.HostedSetup", "app.modules.billing.account.interface.HostedStatus",
            "app.modules.billing.account.interface.CardSetup", "app.modules.billing.account.interface.CardStatus",
            "app.modules.billing.account.interface.MethodPage", "app.modules.billing.account.interface.Profile",
        }:
            return True
        if module in {"app.usecases.billing_catalog", "app.usecases.billing_catalog.config"} and target == "app.modules.billing.common.interface.BillingSettings":
            return True
        if module in {"app.usecases.billing_catalog", "app.usecases.billing_catalog.plans"} and target == "app.modules.billing.catalog.interface.PlanCatalog":
            return True
        if within(module, "app.usecases.inquiry") and target in {
            "app.modules.inquiry.interface.InquiryChange", "app.usecases.inquiry.workflow.Output",
            "app.usecases.inquiry.workflow.InquiryWrite", "app.usecases.inquiry.workflow.with_requesters",
        }:
            return True
        if within(module, "app.usecases.inbox") and target in {
            "app.modules.notification.inbox.interface.InboxItemInfo", "app.modules.notification.inbox.interface.InboxSummaryInfo",
        }:
            return True
        # Only public, immutable result types used in these operations may cross the boundary.
        if target == "app.modules.user.account.interface.MailRecipient":
            return module in {
                "app.usecases.account_recovery.request_password_reset",
                "app.usecases.my_account.request_account_deletion_code",
                "app.usecases.my_account.request_password_change_code",
                "app.usecases.registration.resend_verification_email",
            }
        if module == "app.usecases.sign_in.login" and target == "app.usecases.request_access.principal.Principal":
            return True
        if module in {
            "app.usecases.developer_access.create_api_key", "app.usecases.developer_access.list_api_keys",
            "app.usecases.developer_access.update_api_key_status", "app.usecases.developer_access.delete_api_key",
        } and target == "app.modules.api_key.interface.APIKeyInfo":
            return True
        return standard or target in {
            "app.common.usecase.BaseInput", "app.common.usecase.BaseOutput",
            "app.common.usecase.BaseUseCase",
        } or (
            len(dependency) == module_depth(dependency) + 2 and dependency[:2] == ["app", "modules"]
            and dependency[-3] != "common" and dependency[-2] == "interface"
            and dependency[-1].endswith("Module")
        )
    if not within(module, "app.modules"):
        return True
    owner, layer = parts[depth - 1:depth + 1]
    if parts[2] == "notification" and owner != "inbox":
        owner = "notification"
    if owner == "notification" and dependency[0] in {"smtplib", "celery", "redis"}:
        return False
    if standard:
        return True
    if layer == "module" and parts[2] == "billing" and target in {
        "app.modules.billing.common.access.billing_settings",
        "app.modules.billing.common.access.payment_session",
        "app.modules.billing.common.access.validated_price",
        "app.modules.billing.common.access.current_subscriptions",
        "app.modules.billing.common.access.price_id_for",
        "app.modules.billing.common.access.portal_configuration_id",
        "app.modules.billing.common.access.resolve_customer_id",
    }:
        return True
    if layer == "exceptions" and parts[2] == "billing" and target == "app.modules.billing.common.exceptions.BillingError":
        return True
    if layer == "exceptions":
        return target in {"app.common.exceptions.DomainError", "app.common.exceptions.InvalidField"}
    if layer in {"module", "domain"} and within(target, "app.common.domain"):
        return True
    if parts[depth:] == ["infrastructure", "schema"] and target == "app.infrastructure.database.base.Base":
        return True
    if layer == "infrastructure" and (
        within(target,"app.config.runtime") or target in {
            "app.infrastructure.database.interface.CurrentSession",
            "app.infrastructure.database.interface.OpenSession",
        } or target in {
            "profile_photo":{"app.infrastructure.object_storage.base.ActiveStorage"},
            "inbox":{"app.modules.notification.inbox.domain.events.InboxRealtimeEventType",
                     "app.infrastructure.realtime.interface.NotificationPublisher"},
            "api_key":{"app.modules.api_key.domain.events.KeyPublisher", "app.infrastructure.realtime.interface.NotificationPublisher"},
        }.get(owner, ()) or (target=="app.infrastructure.redis.interface.RedisSource"
            and owner in {"session","login_attempt","verification","oauth"})
    ):
        return True
    if layer == "infrastructure" and dependency[0] != "app":
        return True
    if layer == "infrastructure" and target in ADAPTER_IMPORTS.get(owner, set()):
        return True
    if not within(target, "app.modules"):
        return False
    if layer == "access" and module == "app.modules.billing.common.access":
        layer = "module"
    if layer == "interface" and dependency[depth] == "interface":
        return depth == 4 and dependency[3] == "common" and owner != "common"
    return dependency[depth] in {
        "module": {"interface", "repository", "domain", "exceptions"},
        "interface": set(),
        "repository": {"domain", "exceptions"},
        "domain": {"domain", "exceptions"},
        "infrastructure": {"interface", "repository", "domain", "exceptions", "infrastructure"},
    }.get(layer, set())


def payment_adapter_leak(module: str, node: ast.AST) -> bool:
    if not module.startswith(("app.modules.billing.", "app.routers.v1.billing.",
                              "app.usecases.billing_", "app.http.dependencies.billing")):
        return False
    if ".infrastructure." in module:
        return False
    if isinstance(node, ast.keyword):
        return node.arg == "params" and module.startswith("app.modules.billing.")
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.startswith(("^cs_", "^pm_", "^seti_", "^in_")) or node.value in {
            "stripe-signature", "invoice.stripe.com", "pay.stripe.com", "proration_behavior",
            "payment_behavior", "b4a_managed", "customer.subscription.updated", "invoice.paid",
        }
    return False


ROUTE_METHODS = {
    "get", "post", "put", "patch", "delete", "options", "head", "trace", "api_route", "websocket",
}


def non_endpoint_functions(tree: ast.Module, bindings: dict[str, str]):
    """Only inspect module-level functions. Model methods have their own validation rules."""
    routers = set()
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or not isinstance(node.value, ast.Call):
            continue
        if qualified(node.value.func, bindings) == "fastapi.APIRouter":
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            routers.update(target.id for target in targets if isinstance(target, ast.Name))

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_") or not any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr in ROUTE_METHODS
            and isinstance(decorator.func.value, ast.Name)
            and decorator.func.value.id in routers
            for decorator in node.decorator_list
        ):
            yield node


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

    actions = {
        f"{module}.{node.name}"
        for module, tree, _ in files.values() if within(module, "app.usecases")
        for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("_")
    }

    # A matching workflow may expose use cases and their input types, never
    # arbitrary classes imported by its implementation or internal outputs.
    route_contracts = {
        f"{module}.{node.name}"
        for module, tree, _ in files.values() if within(module, "app.usecases")
        for node in tree.body if isinstance(node, ast.ClassDef) and not node.name.startswith("_")
        if any(
            isinstance(parent, ast.Name) and parent.id in {"BaseInput", "BaseUseCase", "InquiryWrite"}
            for base in node.bases
            for parent in [base.value if isinstance(base, ast.Subscript) else base]
        )
    }

    # Only public response contracts may expose Pydantic schemas to routers.
    schemas = set(SCHEMA_BASES)
    classes = {}
    exports = {}
    for module, tree, refs in files.values():
        if module not in SHARED_SCHEMAS:
            continue
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        for node, target, local, direct in refs:
            if not direct and any(within(target, group) for group in SHARED_SCHEMAS) and node in tree.body:
                exports[f"{module}.{local}"] = target
        for node in tree.body:
            if (
                isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Subscript)
                and qualified(node.value.value, bindings) == "typing.Annotated"
                and isinstance(node.value.slice, ast.Tuple) and len(node.value.slice.elts) >= 2
                and qualified(node.value.slice.elts[0], bindings) in {"str", "app.common.domain.email.Email"}
                and all(
                    isinstance(meta, ast.Call) and qualified(meta.func, bindings) in {
                        "pydantic.Field", "pydantic.BeforeValidator", "pydantic.PlainValidator", "pydantic.PlainSerializer"
                    }
                    for meta in node.value.slice.elts[1:]
                )
            ):
                schemas.add(f"{module}.{node.targets[0].id}")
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
        discovered.update(name for name, target in exports.items() if target in schemas and name not in classes)
        if discovered <= schemas:
            break
        schemas |= discovered

    errors = []
    for path, (module, tree, refs) in files.items():
        query = within(module, "app.queries")
        if query:
            layer = ".".join(module.split(".")[4:])
            if path.name == "__init__.py":
                if tree.body:
                    errors.append(f"{path.relative_to(ROOT)}: query packages must stay empty")
            elif layer not in {"interface", "model", "infrastructure.repository"}:
                errors.append(f"{path.relative_to(ROOT)}: invalid query component layout")
        if within(module, "app.usecases.contracts") or within(module, "app.core") or within(module, "app.common.providers"):
            errors.append(f"{path.relative_to(ROOT)}: retired package")
        if (within(module, "app.modules") or within(module, "app.routers.v1")) and path.name == "__init__.py" and tree.body:
            errors.append(f"{path.relative_to(ROOT)}: module package entry points must stay empty")
        if within(module, "app.modules") and path.name != "__init__.py":
            parts = module.split(".")
            if len(parts) <= module_depth(parts) or (parts[3] == "common" and path.name == "module.py"):
                errors.append(f"{path.relative_to(ROOT)}: groups and shared packages cannot host modules")
        router = within(module, "app.routers")
        lower = any(
            within(module, f"app.{layer}")
            for layer in ("workers", "modules", "usecases", "queries")
        )
        config_owner = module in {
            "app.config.application", "app.config.runtime",
            "app.cli.manage_user_role",  # EMAIL and ROLE are CLI inputs.
        } or (".infrastructure." in module and module.endswith(".config"))
        restricted = any(
            within(module, "app." + layer)
            for layer in ("services", "routers", "http", "models", "utils", "usecases", "modules", "queries")
        )
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        if module.startswith(V1):
            for function in non_endpoint_functions(tree, bindings):
                errors.append(
                    f"{path.relative_to(ROOT)}:{function.lineno}: {function.name} must be a public "
                    "APIRouter endpoint. Move shared router helpers to app.routers.common."
                )
        if not config_owner:
            for node in ast.walk(tree):
                if payment_adapter_leak(module, node):
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: keep payment provider details in the adapter")
                if isinstance(node, (ast.Attribute, ast.Name)) and qualified(node, bindings) in {
                    "os.getenv", "os.environ", "os.environb", "os.getenvb",
                    "dotenv.load_dotenv", "dotenv.dotenv_values", "pydantic_settings.BaseSettings",
                }:
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: read environment only in configuration")
        if path.name == "__init__.py" and within(module, "app.usecases") and tree.body:
            errors.append(f"{path.relative_to(ROOT)}: use case package initializers must stay empty")
        for node, target, local, direct in refs:
            reason = None
            if within(module, "app.common") and target.startswith("app.") and not within(target, "app.common"):
                reason = "common contracts must stay independent of wiring and adapters"
            if within(module, "app.infrastructure") and target.startswith("app.") and not (
                within(target, "app.infrastructure") or (
                    (module.endswith(".provider") or module == "app.infrastructure.observability.display")
                    and within(target, "app.config.runtime") and target.endswith("_config")
                ) or (
                    within(module, "app.infrastructure.observability")
                    and target in {"app.config.runtime.application_config", "app.config.runtime.telemetry_config"}
                ) or any(
                    within(target, prefix) for prefix in (
                        "app.common.exceptions", "app.common.transaction", "app.common.usecase",
                        "app.common.logging", "app.common.events", "app.common.health", "app.common.application"
                    )
                )
            ):
                reason = "shared infrastructure must be independent of domains and application wiring"
            adapter = within(module, "app.modules") and ".infrastructure." in module
            settings = {
                "app.http.dependencies.billing": {"app.config.runtime.billing_inputs"},
                "app.http.dependencies.client": {"app.config.runtime.trust_proxy_headers"},
                "app.http.responses.cookies": {"app.config.runtime.cookie_path", "app.config.runtime.cookie_lifetime"},
            }
            if restricted and not adapter and target not in settings.get(module, ()) and (within(target, "app.config") or (
                ".infrastructure." in target and "config" in target.split(".") and ".infrastructure." not in module
            )):
                reason = "inject policies or adapters instead of importing configuration"
            if not modular_import_allowed(module, target):
                reason = "use public module contracts and keep adapters isolated"

            if lower and any(
                within(target, prefix) for prefix in ("app.routers", "app.main")
            ):
                reason = "lower layers must not depend on routers or app.main"
            if (router or within(module, "app.http")) and within(target, "app.usecases") and (
                target not in actions and not (router and target in route_contracts) and not (module == AUTH_DEPS and target == "app.usecases.request_access.principal.Principal")
            ):
                reason = "import only public use cases, input types and approved HTTP entry points"
            if router and within(target, "app.infrastructure"):
                reason = "routers must not import infrastructure directly"
            if router and any(within(target, prefix) for prefix in DB_MODULES):
                reason = "routers must delegate database work to services"
            if (
                router
                and any(within(target, group) for group in SHARED_SCHEMAS)
                and (direct or target not in schemas)
            ):
                reason = "routers may import model schemas/enums only, not ORM/repositories/modules"
            if reason:
                errors.append(
                    f"{path.relative_to(ROOT)}:{node.lineno}: {reason} ({target})"
                )
        # Dynamic imports hide dependencies from this static contract.
        if router or within(module, "app.http") or lower:
            validation_errors = {
                statement for model in tree.body if isinstance(model, ast.ClassDef)
                and any(qualified(base, bindings) in {"pydantic.BaseModel", "app.routers.common.requests.RequestModel"} for base in model.bases)
                for method in model.body if isinstance(method, ast.FunctionDef)
                and any(isinstance(d, ast.Call) and qualified(d.func, bindings) in {
                    "pydantic.field_validator", "pydantic.model_validator"
                } for d in method.decorator_list)
                for statement in ast.walk(method) if isinstance(statement, ast.Raise)
                and isinstance(statement.exc, ast.Call) and qualified(statement.exc.func, bindings) == "ValueError"
            } if router else set()
            for node in ast.walk(tree):
                workflow_route = module.startswith(V1)
                if query and isinstance(node, ast.Attribute) and node.attr in QUERY_WRITES:
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: queries must be read-only ({node.attr})")
                if workflow_route and isinstance(node, ast.Attribute) and node.attr == "state":
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: route must not read infrastructure from app state")
                if (workflow_route or module == AUTH_DEPS or within(module, "app.usecases")) and isinstance(node, (ast.Try, ast.TryStar, ast.Raise)) and node not in validation_errors:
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
