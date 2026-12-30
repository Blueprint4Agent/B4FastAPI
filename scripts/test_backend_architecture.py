"""Regression fixtures for generic response schemas without weakening ORM boundaries."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check_backend_architecture as checker


class QueryBoundaryTests(unittest.TestCase):
    def test_only_use_cases_consume_public_query_contracts(self):
        allowed = checker.modular_import_allowed
        query = "app.queries.user.directory"
        operation = "app.usecases.user_directory.list_users"
        port = query + ".interface.UserDirectoryQueryRepository"
        model = query + ".model.UserDirectoryPage"
        for target in (port, model):
            self.assertTrue(allowed(operation, target))
            for source in ("app.routers.v1.auth.admin", "app.modules.user.directory.module",
                           "app.modules.user.directory.infrastructure.repository",
                           "app.queries.admin.users.infrastructure.repository", "app.workers.billing"):
                self.assertFalse(allowed(source, target), source)
        self.assertFalse(allowed(operation, query + ".infrastructure.repository.SqlUserDirectoryQueryRepository"))
        self.assertFalse(allowed(operation, query + ".interface._PrivateQueryRepository"))
        self.assertTrue(allowed(query + ".interface", model))
        self.assertFalse(allowed(query + ".model", port))

    def test_query_schema_grants_are_local_to_the_sql_adapter(self):
        allowed = checker.modular_import_allowed
        query = "app.queries.user.directory"
        adapter = query + ".infrastructure.repository"
        for target in ("app.modules.user.common.infrastructure.schema.User",
                       "app.modules.auth.identity.infrastructure.schema.AuthIdentity"):
            self.assertTrue(allowed(adapter, target))
            for source in (query + ".interface", query + ".model",
                           "app.queries.admin.users.infrastructure.repository"):
                self.assertFalse(allowed(source, target))
        self.assertTrue(allowed(adapter, "app.infrastructure.database.interface.CurrentSession"))
        for target in ("app.infrastructure.database.interface.OpenSession",
                       "app.modules.auth.credential.infrastructure.schema.Credential",
                       "app.modules.auth.identity.repository.IdentityRepository",
                       "app.modules.auth.identity.interface.IdentityModule",
                       "app.modules.auth.identity.infrastructure.repository.SqlIdentityRepository",
                       "sqlalchemy.update", "sqlalchemy.text", "sqlalchemy", "asyncpg"):
            self.assertFalse(allowed(adapter, target), target)

    def test_query_tree_rejects_writes_and_dynamic_imports(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "src/backend/app"
            folder = app / "queries/user/directory/infrastructure"
            folder.mkdir(parents=True)
            path = folder / "repository.py"
            for code, expected in (
                ("from sqlalchemy import select as read\ndb.execute(read(User.id))", 0),
                ("db.commit()", 1), ("db.add(row)", 1), ("session.delete(row)", 1),
                ("select(User.id).with_for_update()", 1),
                ("from sqlalchemy import delete as remove", 1),
                ("__import__('app.modules.auth.identity.module')", 1),
            ):
                path.write_text(code)
                with self.subTest(code=code), patch.object(checker, "ROOT", root), patch.object(
                    checker, "APP", app
                ), redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                    self.assertEqual(checker.main(), expected)


class GenericSchemaBoundaryTests(unittest.TestCase):
    def test_request_layers_do_not_configure_their_own_loggers(self):
        for module in ("app.routers.v1.auth.login", "app.usecases.sign_in.login",
                       "app.modules.auth.session.module", "app.modules.notification.mail.infrastructure.queue"):
            for target in ("logging", "logging.getLogger", "app.common.logging.get_logger"):
                self.assertFalse(checker.modular_import_allowed(module, target), (module, target))

    def test_contained_error_reporting_is_limited_to_modules_and_adapters(self):
        report = "app.common.logging.report_error"
        for module in ("app.modules.auth.session.module", "app.modules.user.profile_photo.infrastructure.storage"):
            self.assertTrue(checker.modular_import_allowed(module, report))
        for module in ("app.routers.v1.auth.login", "app.usecases.sign_in.login",
                       "app.modules.auth.session.domain.policy", "app.modules.auth.session.infrastructure.repository"):
            self.assertFalse(checker.modular_import_allowed(module, report))

    def test_v1_registration_and_workflow_boundaries(self):
        allowed = checker.modular_import_allowed
        registry = "app.routers.v1.router"
        self.assertTrue(allowed(registry, "app.routers.v1.auth.login"))
        self.assertFalse(allowed(registry, "app.usecases.sign_in.login.Login"))
        self.assertFalse(allowed("app.routers.v1.unknown", "app.usecases.sign_in.login.Login"))
        directory = "app.routers.v1.auth.admin"
        self.assertTrue(allowed(directory, "app.usecases.user_directory.list_users.ListUsers"))
        self.assertFalse(allowed(directory, "app.usecases.admin.status.GetStatus"))
        self.assertFalse(allowed("app.routers.v1.admin.status", "app.usecases.user_directory.list_users.ListUsers"))
        self.assertFalse(allowed("app.routers.v1.auth.me", "app.routers.v1.auth.login.LoginForm"))

    def test_account_routes_only_see_the_matching_public_workflow(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.auth.login"
        self.assertTrue(allowed(route, "app.usecases.sign_in.login.Login"))
        self.assertTrue(allowed(route, "app.usecases.sign_in.login.Input"))
        self.assertTrue(allowed(route, "app.injection.inject"))
        self.assertFalse(allowed(route, "app.usecases.registration.register_user.RegisterUser"))
        self.assertFalse(allowed(route, "app.usecases.sign_in"))
        self.assertTrue(allowed(route, "pydantic.BaseModel"))
        self.assertFalse(allowed("app.usecases.sign_in.login", "pydantic.BaseModel"))
        self.assertFalse(allowed("app.usecases.sign_in.login", "app.routers.v1.auth.login.LoginResponse"))
        for target in (
            "app.services.auth.AuthService", "app.modules.user.account.interface.AccountModule",
            "app.modules.user.account.users", "app.usecases.registration",
            "app.usecases.sign_in.login.login", "app.infrastructure.database",
            "app.infrastructure.object_storage.base.ObjectStorage", "app.models.user.UserResponse", "redis.Redis", "app.deps.get_object_storage",
        ):
            self.assertFalse(allowed(route, target), target)
        self.assertFalse(allowed("app.usecases.sign_in", "app.modules.user.account.infrastructure.repository.SqlAccountRepository"))
        self.assertFalse(allowed("app.usecases.sign_in.login", "app.modules.user.account.users"))
        self.assertFalse(allowed("app.modules.user.profile.infrastructure.repository", "app.models.api_key.APIKey"))

    def test_account_routes_cannot_import_validation_policies(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.auth.me"
        self.assertFalse(allowed(route, "app.usecases.account_validation.normalize_location"))
        self.assertFalse(allowed(route, "app.usecases.account_validation.EMAIL_PATTERN"))
        self.assertTrue(allowed("app.modules.billing.account.module", "app.common.domain.email.Email"))
        password = "app.modules.auth.credential.domain.password.Password"
        nickname = "app.modules.user.common.domain.nickname.Nickname"
        self.assertTrue(allowed("app.modules.auth.credential.domain.entity", password))
        self.assertTrue(allowed("app.modules.user.account.domain.entity", nickname))
        self.assertFalse(allowed("app.modules.user.account.module", password))
        self.assertFalse(allowed("app.modules.auth.credential.module", nickname))
        self.assertFalse(allowed(route, password))
        self.assertFalse(allowed(route, nickname))
        self.assertFalse(allowed(route, "app.modules.user.profile.domain.profile_location.LOCATION_CODES"))
        self.assertFalse(allowed(route, "app.routers.profile_location.LOCATION_CODES"))

    def test_shared_email_can_cross_workflow_and_repository_boundaries(self):
        allowed = checker.modular_import_allowed
        email = "app.common.domain.email.Email"
        self.assertTrue(allowed("app.usecases.sign_in.login", email))
        self.assertTrue(allowed("app.modules.auth.identity.repository", email))
        self.assertTrue(allowed("app.modules.user.account.infrastructure.repository", email))
        self.assertFalse(allowed("app.usecases.sign_in.login", "pydantic.EmailStr"))
        self.assertFalse(allowed("app.routers.v1.auth.login", "app.modules.auth.credential.domain.password.Password"))

    def test_usecase_package_stays_empty(self):
        for source, expected in (
            ("", 0),
            ("from .login import login\n__all__ = ['login']", 1),
            ("from .login import Input", 1),
            ("async def login(): pass", 1),
            ("from .login import login\nlogin()", 1),
        ):
            with self.subTest(source=source), TemporaryDirectory() as directory:
                root = Path(directory)
                app = root / "src/backend/app"
                package = app / "usecases/sign_in"
                package.mkdir(parents=True)
                (package / "__init__.py").write_text(source)
                with patch.object(checker, "ROOT", root), patch.object(checker, "APP", app), redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                    self.assertEqual(checker.main(), expected)

    def test_http_transport_boundaries(self):
        allowed = checker.modular_import_allowed
        self.assertTrue(allowed("app.routers.v1.auth.login", "app.http.dependencies.client.CurrentClient"))
        self.assertTrue(allowed("app.main", "app.http.middleware.PrefixPathMiddleware"))
        for target in (
            "app.routers.v1.events.RealtimeStreamEvent", "app.modules.auth.session.interface.SessionModule",
            "app.infrastructure.redis.provider.redis_manager", "app.main.app", "app.deps.get_current_user",
        ):
            self.assertFalse(allowed("app.http.openapi", target), target)
        for caller in ("app.usecases.session.refresh_token", "app.modules.user.account.module", "app.common.events"):
            self.assertFalse(allowed(caller, "app.http.dependencies.cookies.CurrentRefreshCookies"), caller)

    def test_request_and_response_helpers_stay_separate(self):
        allowed = checker.modular_import_allowed
        auth = "app.http.dependencies.authentication"
        self.assertTrue(allowed("app.routers.v1.auth.me", auth + ".SessionUser"))
        self.assertFalse(allowed("app.routers.v1.auth.me", auth + ".get_current_user"))
        self.assertFalse(allowed(auth, "app.routers.common.responses.UserResponse"))
        self.assertTrue(allowed(auth, "app.usecases.request_access.principal.Principal"))
        self.assertFalse(allowed("app.http.responses.cookies", "app.http.dependencies.cookies.RefreshCookies"))
        self.assertTrue(allowed("app.http.dependencies.cookies", "app.http.responses.cookies.refresh_cookie_names"))
        self.assertFalse(allowed("app.http.dependencies.cookies", "app.http.responses.cookies.set_refresh_cookies"))
        self.assertFalse(allowed("app.http.dependencies.cookies", "app.http.responses.cookies.clear_refresh_cookies"))

    def test_refresh_cookie_writes_require_the_auth_decorator(self):
        allowed = checker.modular_import_allowed
        cookies = "app.http.responses.cookies."
        for name in ("login", "session", "oauth"):
            route = "app.routers.v1.auth." + name
            self.assertTrue(allowed(route, cookies + "with_refresh_cookies"))
            self.assertFalse(allowed(route, cookies + "set_refresh_cookies"))
            self.assertEqual(allowed(route, cookies + "RefreshRedirect"), name == "oauth")
            self.assertEqual(allowed(route, cookies + "RefreshSession"), name != "oauth")
        self.assertFalse(allowed("app.routers.v1.inbox", cookies + "with_refresh_cookies"))

    def test_common_urls_and_cookie_cleanup_have_specific_callers(self):
        allowed = checker.modular_import_allowed
        urls = "app.routers.common.urls"
        self.assertTrue(allowed(urls, "fastapi.Request"))
        self.assertFalse(allowed(urls, "app.routers.v1.auth.oauth.OAuthProvider"))
        self.assertFalse(allowed(urls, "app.usecases.oauth.start_login.StartOAuthLogin"))
        for name in ("oauth", "session", "me", "login"):
            route = "app.routers.v1.auth." + name
            self.assertEqual(allowed(route, urls + ".oauth_callback_uri"), name == "oauth")
            self.assertFalse(allowed(route, urls + ".unapproved"))
            self.assertEqual(
                allowed(route, "app.http.responses.cookies.clear_refresh_cookies"),
                name in {"session", "me"},
            )

    def test_v1_top_level_functions_are_public_endpoints(self):
        prefix = "from fastapi import APIRouter as Router\napi = Router()\n"
        for source, expected in (
            ("def _helper(): pass", 1),
            ("async def helper(): pass", 1),
            ("@inject\nasync def helper(): pass", 1),
            ("@other.get('/')\ndef helper(): pass", 1),
            ("@api.get('/')\ndef _private(): pass", 1),
            ("@api.post('/')\n@inject\nasync def create(): pass", 0),
            ("@api.get('/')\ndef read(): pass", 0),
            ("class Form:\n    def validate(self): pass", 0),
        ):
            with self.subTest(source=source), TemporaryDirectory() as directory:
                root = Path(directory)
                app = root / "src/backend/app"
                path = app / "routers/v1/auth/login.py"
                path.parent.mkdir(parents=True)
                path.write_text(prefix + source)
                with (
                    patch.object(checker, "ROOT", root),
                    patch.object(checker, "APP", app),
                    redirect_stderr(StringIO()),
                    redirect_stdout(StringIO()),
                ):
                    self.assertEqual(checker.main(), expected)

    def test_webhook_boundaries(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.billing.webhook"
        self.assertTrue(allowed(route, "app.usecases.billing_webhook.receive.ReceiveWebhook"))
        for target in ("app.services.billing_notifications.BillingNotificationService",
                       "app.models.billing.BillingCustomers", "app.modules.billing.common.payments",
                       "app.usecases.billing_subscription.sync_subscription"):
            self.assertFalse(allowed(route, target))
            self.assertFalse(allowed("app.usecases.billing_webhook.receive", target))
        self.assertFalse(allowed("app.modules.billing.common.infrastructure.repository", "app.models.user.User"))

    def test_invoice_and_portal_boundaries(self):
        allowed = checker.modular_import_allowed
        for workflow, contract, action in (
            ("billing_invoices", "BillingInvoiceDetail", "invoice_detail"),
            ("billing_portal", "BillingPortalForm", "create_portal_session"),
        ):
            route = "app.routers.v1.billing." + workflow.removeprefix("billing_")
            self.assertTrue(allowed(route, f"app.usecases.{workflow}.{action}.Input"))
            self.assertFalse(allowed(route, f"app.usecases.contracts.{workflow}.{contract}"))
            for target in (
                "app.services.billing.BillingService", "app.models.billing.BillingCustomers",
                "app.modules.billing.common.billing", "app.modules.billing.common.interface.BillingModule",
                "app.modules.billing.common.infrastructure.stripe.provider.StripeProvider",
            ):
                self.assertFalse(allowed(route, target), target)
            operation = f"app.usecases.{workflow}.{action}"
            module_name = "BillingInvoiceModule" if workflow == "billing_invoices" else "BillingPortalModule"
            leaf = "invoice" if workflow == "billing_invoices" else "portal"
            self.assertTrue(allowed(operation, f"app.modules.billing.{leaf}.interface.{module_name}"))
            self.assertFalse(allowed(operation, f"app.modules.billing.common.interface.{module_name}"))
            for target in ("app.modules.billing.common.billing", "app.modules.billing.common.repository.CustomerRepository",
                           "app.modules.billing.common.domain.provider.PaymentSession"):
                self.assertFalse(allowed(operation, target), target)

    def test_retired_packages_and_transport_boundaries(self):
        allowed = checker.modular_import_allowed
        for target in ("app.core.error", "app.bootstrap.lifespan", "app.utils.cookies", "app.common.providers.mail"):
            self.assertFalse(allowed("app.main", target))
        self.assertFalse(allowed("app.modules.user.profile_photo.infrastructure.image", "app.http.exception_handlers.HTTP_ERRORS"))
        self.assertFalse(allowed("app.http.exception_handlers", "app.modules.api_key.exceptions.APIKeyError"))
        self.assertTrue(allowed("app.http.exception_handlers", "app.common.exceptions.DomainError"))
        self.assertFalse(allowed("app.modules.notification.inbox.infrastructure.events", "app.infrastructure.realtime.publisher.publish_user_notification"))
        self.assertFalse(allowed("app.usecases.health.get_readiness", "app.infrastructure.observability.provider.check_dependencies"))

    def test_use_cases_only_see_public_module_contracts(self):
        for workflow, target in (
            ("developer_access.create_api_key", "app.modules.api_key.domain.events.KeyPublisher"),
            ("my_account.delete_account", "app.modules.auth.session.domain.token.TokenCleanup"),
            ("events.stream_events", "app.infrastructure.realtime.interface.EventStream"),
            ("startup.client_profile", "app.infrastructure.application.interface.ApplicationInfo"),
            ("billing_account.profile", "app.modules.billing.account.module.BillingAccountModuleImpl"),
        ):
            self.assertFalse(checker.modular_import_allowed(f"app.usecases.{workflow}", target))

    def test_event_and_readiness_boundaries(self):
        allowed = checker.modular_import_allowed
        stream = "app.usecases.events.stream_events"
        ready = "app.usecases.health.get_readiness"
        self.assertTrue(allowed("app.routers.v1.events", stream + ".StreamEvents"))
        self.assertFalse(allowed("app.routers.v1.events", ready + ".get_readiness"))
        self.assertTrue(allowed(stream, "app.common.events.EventStream"))
        self.assertTrue(allowed(ready, "app.common.health.DependencyProbe"))
        self.assertFalse(allowed("app.usecases.health.check_billing_connection", "app.common.health.DependencyProbe"))

    def test_billing_probe_boundaries(self):
        allowed = checker.modular_import_allowed
        for caller in ("app.main", "app.routers.v1.admin.status",
                       "app.usecases.startup.initialize_billing",
                       "app.usecases.health.check_billing_connection"):
            for target in ("app.services.billing.BillingService", "app.modules.billing.common.payments",
                           "app.config.runtime.billing_config", "app.modules.billing.common.infrastructure.stripe.provider.StripeProvider"):
                self.assertFalse(allowed(caller, target))
        self.assertTrue(allowed("app.main", "app.usecases.startup.bootstrap.initialize"))
        self.assertFalse(allowed("app.usecases.admin.status", "app.usecases.health.check_billing_connection.check_billing_connection"))
        self.assertTrue(allowed("app.usecases.admin.status", "app.modules.billing.operations.interface.BillingOperationsModule"))

    def test_admin_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.admin.status"
        self.assertTrue(allowed(route, "app.usecases.admin.status.GetStatus"))
        for target in ("app.services.admin.AdminService", "app.models.admin.AdminStatusResponse",
                       "app.deps.StorageDependency", "app.modules.admin.admin_module",
                       "app.modules.admin.demo.interface.DemoModule", "app.usecases.health"):
            self.assertFalse(allowed(route, target))
        for target in ("app.modules.user.account.repository.AccountRepository", "app.models.user.Users",
                       "app.modules.auth.identity.repository.IdentityRepository", "app.modules.admin.demo.infrastructure.cache.AdminDemoSnapshots"):
            self.assertFalse(allowed("app.modules.admin.demo.module", target))
            self.assertFalse(allowed("app.usecases.admin.demo_users", target))

    def test_billing_reconciliation_boundary(self):
        worker = "app.workers.billing"
        allowed = checker.modular_import_allowed
        self.assertTrue(allowed(worker, "app.usecases.billing_subscription.reconcile_subscriptions.reconcile_subscriptions"))
        for target in ("app.services.billing_reconciliation.reconcile_subscriptions",
                       "app.models.billing.BillingCustomers", "app.modules.billing.common.billing",
                       "app.modules.billing.webhook.infrastructure.repository.SqlBillingRepository"):
            self.assertFalse(allowed(worker, target))
            self.assertFalse(allowed("app.usecases.billing_subscription.reconcile_subscriptions", target))

    def test_billing_subscription_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.billing.subscription"
        self.assertTrue(allowed(route, "app.usecases.billing_subscription.subscription.GetSubscription"))
        self.assertFalse(allowed(route, "app.usecases.contracts.billing_subscription.BillingChangeForm"))
        for target in (
            "app.models.billing.BillingCustomers", "app.services.billing.BillingService",
            "app.modules.billing.subscription.interface.BillingSubscriptionModule", "app.modules.billing.common.billing",
            "app.modules.billing.common.infrastructure.schema.BillingCheckout",
        ):
            self.assertFalse(allowed(route, target), target)
        action = "app.usecases.billing_subscription.sync_subscription"
        self.assertTrue(allowed(action, "app.modules.billing.subscription.interface.BillingSubscriptionModule"))
        for target in ("app.modules.billing.common.repository.CustomerRepository", "app.modules.billing.common.billing",
                       "app.modules.billing.common.domain.provider.PaymentSession", "app.services.billing.BillingService"):
            self.assertFalse(allowed(action, target), target)

    def test_billing_account_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.billing.account"
        self.assertTrue(allowed(route, "app.usecases.billing_account.profile.GetProfile"))
        self.assertFalse(allowed(route, "app.usecases.contracts.billing_account.BillingProfileForm"))
        for target in (
            "app.services.billing.BillingService", "app.models.billing.BillingCustomers",
            "app.modules.billing.common.billing", "app.modules.billing.account.interface.BillingAccountModule",
            "app.modules.billing.common.infrastructure.schema.BillingCustomer", "app.usecases.billing_catalog",
        ):
            self.assertFalse(allowed(route, target), target)
        repo = "app.modules.billing.common.infrastructure.repository"
        for target in ("app.models.billing.BillingCheckout", "app.models.user.User",
                       "app.modules.user.account.repository.AccountRepository"):
            self.assertFalse(allowed(repo, target), target)
        action = "app.usecases.billing_account.manage_method"
        self.assertFalse(allowed(action, "app.modules.billing.common.billing"))
        self.assertFalse(allowed(action, "app.modules.billing.common.domain.provider.PaymentSession"))

    def test_payment_provider_boundary(self):
        import ast

        stripe = "app.modules.billing.common.infrastructure.stripe"
        self.assertFalse(checker.modular_import_allowed("app.modules.billing.common.infrastructure.repository", "stripe"))
        for source in ('client.update(params={})', 'host = "pay.stripe.com"', 'pattern = "^pm_[a-z]+$"'):
            nodes = list(ast.walk(ast.parse(source)))
            self.assertTrue(any(checker.payment_adapter_leak("app.modules.billing.account.module", n) for n in nodes))
            self.assertFalse(any(checker.payment_adapter_leak(stripe + ".session", n) for n in nodes))

    def test_billing_catalog_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.billing.catalog"
        self.assertTrue(allowed(route, "app.usecases.billing_catalog.plans.ListPlans"))
        self.assertFalse(allowed(route, "app.usecases.contracts.billing_catalog.BillingPlansResponse"))
        for target in (
            "app.models.billing.BillingPlansResponse", "app.services.billing.BillingService",
            "app.modules.billing.common.billing", "app.modules.billing.catalog.interface.BillingCatalogModule",
            "app.modules.billing.common.infrastructure.stripe.provider.StripeProvider",
        ):
            self.assertFalse(allowed(route, target), target)
        for source in (route, "app.services.billing", "app.services.billing_notifications",
                       "app.usecases.billing_catalog.plans", "app.modules.billing.account.module"):
            self.assertFalse(allowed(source, "stripe.StripeClient"), source)
        self.assertTrue(allowed("app.modules.billing.common.infrastructure.stripe.provider", "stripe"))
        self.assertFalse(allowed("app.modules.billing.account.module", "app.modules.user.account.repository.AccountRepository"))

    def test_inquiry_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.inquiries"
        self.assertTrue(allowed(route, "app.usecases.inquiry.list_inquiries.ListInquiries"))
        self.assertFalse(allowed(route, "app.usecases.contracts.inquiry.InquiryPage"))
        for target in (
            "app.services.inquiry.InquiryService", "app.models.inquiry.InquiryPage",
            "app.modules.inquiry.interface.InquiryModule", "app.modules.inquiry.inquiries",
            "app.modules.inquiry.infrastructure.schema.InquiryRow",
        ):
            self.assertFalse(allowed(route, target), target)
        self.assertFalse(allowed("app.modules.inquiry.infrastructure.repository", "app.models.user.User"))
        self.assertFalse(allowed("app.modules.inquiry.infrastructure.repository", "app.modules.user.account.repository.AccountRepository"))
        self.assertFalse(allowed("app.usecases.inquiry.reply", "app.modules.inquiry.inquiries"))

    def test_inbox_ownership(self):
        allowed = checker.modular_import_allowed
        route = "app.routers.v1.inbox"
        self.assertTrue(allowed(route, "app.usecases.inbox.get_summary.GetSummary"))
        self.assertFalse(allowed(route, "app.usecases.contracts.inbox.InboxItem"))
        for target in (
            "app.services.inbox.InboxService", "app.models.inbox.InboxPage",
            "app.modules.notification.inbox.interface.InboxModule", "app.modules.notification.inbox.inbox",
            "app.modules.notification.inbox.infrastructure.schema.InboxRow",
        ):
            self.assertFalse(allowed(route, target), target)
        self.assertFalse(allowed("app.modules.notification.inbox.infrastructure.repository", "app.models.user.User"))
        self.assertFalse(allowed("app.modules.notification.inbox.infrastructure.repository", "app.modules.user.account.repository.AccountRepository"))
        self.assertFalse(allowed("app.usecases.inbox.read_item", "app.modules.notification.inbox.inbox"))

    def test_outbox_actions_only_consume_the_notification_contract(self):
        allowed = checker.modular_import_allowed
        action = "app.usecases.notifications.deliver_notifications"
        self.assertTrue(allowed(action, "app.modules.notification.outbox.interface.OutboxModule"))
        for target in (
            "app.modules.notification.outbox.outbox", "app.services.notifications.deliver_notifications",
            "app.modules.notification.outbox.infrastructure.schema.NotificationRow", "app.models.notification.Notification",
        ):
            self.assertFalse(allowed(action, target), target)
        adapter = "app.modules.notification.outbox.infrastructure.repository"
        self.assertFalse(allowed(adapter, "app.models.notification.Notification"))
        self.assertFalse(allowed(adapter, "app.modules.billing.common.repository.CustomerRepository"))
        self.assertFalse(allowed(adapter, "app.infrastructure.database.provider.get_db"))

    def test_notification_adapters_depend_only_on_transport_interfaces(self):
        allowed = checker.modular_import_allowed
        adapter = "app.modules.notification.common.infrastructure.delivery"
        self.assertTrue(allowed(adapter, "app.infrastructure.mail.interface.MailTransport"))
        self.assertTrue(allowed(adapter, "app.infrastructure.celery.interface.TaskPublisher"))
        self.assertTrue(allowed(adapter, "app.infrastructure.redis.interface.HashWriter"))
        for target in (
            "app.infrastructure.redis.hash_writer.RedisHashWriter",
            "app.infrastructure.mail.smtp.SMTPMailTransport", "app.infrastructure.mail.provider.mail_transport",
            "app.infrastructure.celery.client.CeleryPublisher", "app.infrastructure.celery.provider.task_publisher",
            "app.infrastructure.mail.config.MailConfig", "celery.Celery", "smtplib.SMTP", "redis.Redis",
        ):
            self.assertFalse(allowed(adapter, target), target)

    def test_session_workflow_imports(self):
        for name, action in (("oauth", "start_login.StartOAuthLogin"), ("sign_in", "login.Login"), ("session", "logout.Logout")):
            package = f"app.usecases.{name}"
            self.assertFalse(checker.modular_import_allowed(package, "app.modules.auth.session.session"))
            for other in ("oauth", "sign_in", "session"):
                self.assertEqual(checker.modular_import_allowed(
                    "app.routers.v1.auth." + ("login" if other == "sign_in" else other), f"{package}.{action}"
                ), name == other)
        self.assertFalse(checker.modular_import_allowed("app.usecases.session.logout", "app.modules.user.account.users"))
        self.assertFalse(checker.modular_import_allowed("app.usecases.session.logout", "app.modules.auth.session.session"))

    def check_fixture(self, models: str, imported: str) -> int:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "src/backend/app"
            (app / "routers/common").mkdir(parents=True)
            (app / "routers/common/responses.py").write_text(models)
            (app / "routers/list.py").write_text(
                f"from app.routers.common.responses import {imported}\n"
            )
            with (
                patch.object(checker, "ROOT", root),
                patch.object(checker, "APP", app),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                return checker.main()

    def test_generic_pydantic_response_is_allowed(self):
        """Scenario: routers can import a concretely specialized Pydantic response."""
        # Given / When / Then: generic and concrete schema inheritance resolves safely.
        self.assertEqual(
            self.check_fixture(
                "from pydantic import BaseModel\n"
                "from typing import Generic, TypeVar\n"
                "T = TypeVar('T')\n"
                "class Page(BaseModel, Generic[T]): pass\n"
                "class Response(Page[str]): pass\n",
                "Response",
            ),
            0,
        )

    def test_generic_alone_or_repository_mixin_is_rejected(self):
        """Scenario: Generic does not grant schema status to repositories or mixed classes."""
        # Given / When / Then: no Pydantic base or an unapproved mixin still fails.
        for declaration in (
            "class Response(Generic[T]): pass\n",
            "class Repository: pass\nclass Response(BaseModel, Repository, Generic[T]): pass\n",
        ):
            with self.subTest(declaration=declaration):
                self.assertEqual(
                    self.check_fixture(
                        "from pydantic import BaseModel\n"
                        "from typing import Generic, TypeVar\n"
                        "T = TypeVar('T')\n" + declaration,
                        "Response",
                    ),
                    1,
                )


class ModuleBoundaryTests(unittest.TestCase):
    def test_configuration_boundaries(self):
        for path, source, expected in (
            ("services/auth.py", "from app.config.runtime import session_config", 1),
            ("routers/auth.py", "from app import config", 1),
            ("models/user.py", "from app.infrastructure.mail.config import MailConfig", 1),
            ("modules/user/domain/entity.py", "import os as env\nname = env.environ['NAME']", 1),
            ("usecases/login.py", "from os import getenv as read\nlimit = read('LIMIT')", 1),
            ("modules/session/infrastructure/token.py", "import os\nkey = os.getenv('KEY')", 1),
            ("infrastructure/mail/config.py", "import os\nhost = os.getenv('HOST')", 0),
            ("services/login.py", "from app.modules.auth.authorization import access_policy", 0),
        ):
            with self.subTest(path=path), TemporaryDirectory() as directory:
                root = Path(directory)
                app = root / "src/backend/app"
                (app / path).parent.mkdir(parents=True)
                (app / path).write_text(source)
                with patch.object(checker, "ROOT", root), patch.object(checker, "APP", app), redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                    self.assertEqual(checker.main(), expected)

    def test_shared_providers_stay_outside_domain_adapters(self):
        allowed = checker.modular_import_allowed
        self.assertTrue(allowed("app.modules.admin.status.module", "app.common.health.StatusProbe"))
        self.assertFalse(allowed("app.modules.admin.demo.module", "app.common.health.StatusProbe"))
        for owner in ("app.modules.admin.status.infrastructure.config", "app.usecases.health.get_readiness", "app.routers.v1.admin.status"):
            self.assertFalse(allowed(owner, "app.infrastructure.database.provider.get_engine"))
        self.assertTrue(allowed("app.infrastructure.realtime.provider", "app.infrastructure.redis.provider.get_redis_client"))

    def test_resource_boundaries(self):
        for path, source in [
            ("common/usecase.py", "from app.modules.user import users"),
            ("common/usecase.py", "from app.infrastructure.mail.provider import mail_transport"),
            ("infrastructure/mail/provider.py", "from app.modules.notification.outbox.module import OutboxModuleImpl"),
            ("infrastructure/database/session.py", "from app.models.user import User"),
            ("infrastructure/redis/client.py", "from app.infrastructure.database.provider import get_db"),
            ("routers/v1/example.py", "from app.infrastructure.database.provider import get_db"),
            ("routers/v1/example.py", "from app.infrastructure.database.session import Database"),
            ("routers/v1/admin/status.py", "from app.infrastructure.object_storage.base import ObjectStorage"),
        ]:
            with self.subTest(path=path, source=source), TemporaryDirectory() as directory:
                root = Path(directory)
                app = root / "src/backend/app"
                (app / path).parent.mkdir(parents=True)
                (app / path).write_text(source)
                with patch.object(checker, "ROOT", root), patch.object(checker, "APP", app), redirect_stderr(StringIO()):
                    self.assertEqual(checker.main(), 1)

    def test_public_interface_uses_only_standard_library_types(self):
        module = "app.modules.user.account.interface"
        self.assertTrue(checker.modular_import_allowed(module, "typing.Protocol"))
        for target in ("app.modules.user.account.domain.entity.User", "app.models.user.User", "pydantic.BaseModel"):
            with self.subTest(target=target):
                self.assertFalse(checker.modular_import_allowed(module, target))

    def test_application_code_cannot_resolve_dependencies(self):
        allowed = checker.modular_import_allowed
        for source in ("app.usecases.registration", "app.usecases.sign_in.login",
                       "app.modules.user.account.module", "app.modules.user", "app.routers.v1.admin.status"):
            for target in ("app.injection.container", "app.injection.Container",
                           "app.modules.auth.credential.infrastructure.password_hasher.StoredPasswordHasher"):
                self.assertFalse(allowed(source, target), (source,target))
        self.assertTrue(allowed("app.usecases.sign_in.login","app.injection.inject"))
        self.assertFalse(allowed("app.modules.auth.credential.module","app.injection.inject"))

    def test_only_use_cases_can_declare_transactional_operations(self):
        allowed = checker.modular_import_allowed
        workflow = "app.usecases.registration.register_user"
        self.assertTrue(allowed(workflow, "app.injection.transactional"))
        self.assertFalse(allowed(workflow, "app.common.transaction.Transactions"))
        self.assertFalse(allowed(workflow, "app.infrastructure.transaction.TransactionExecutor"))
        for caller in ("app.routers.v1.auth.signup", "app.modules.user.account.module",
                       "app.modules.user.account.infrastructure.repository"):
            self.assertFalse(allowed(caller, "app.injection.transactional"))

    def test_module_package_boundaries(self):
        allowed = checker.modular_import_allowed
        path = "app.modules.auth.credential.infrastructure.repository.SqlCredentialRepository"
        self.assertFalse(allowed("app.modules.auth.credential", path))
        for source in ("app.modules.user", "app.modules.auth.credential.module", "app.usecases.sign_in.login"):
            self.assertFalse(allowed(source, path))
        self.assertFalse(allowed("app.modules.user", "app.modules.auth.credential.credentials"))
        self.assertFalse(allowed("app.usecases.registration", "app.bindings.access.users"))
        self.assertFalse(allowed("app.modules.user", "app.modules.auth.credential.repository.CredentialRepository"))
        self.assertFalse(allowed("app.usecases.registration", "app.modules.auth.credential.module.CredentialModuleImpl"))

    def test_groups_do_not_grant_sibling_access(self):
        allowed = checker.modular_import_allowed
        for group, left, right in (
            ("auth", "identity", "credential"),
            ("admin", "demo", "status"),
            ("user", "profile", "account"),
            ("user", "account", "directory"),
            ("billing", "operations", "catalog"),
            ("billing", "checkout", "subscription"),
            ("billing", "webhook", "subscription"),
            ("notification", "outbox", "mail"),
        ):
            with self.subTest(group=group, source=left):
                source = f"app.modules.{group}.{left}"
                sibling = f"app.modules.{group}.{right}"
                self.assertTrue(allowed(source + ".module", source + ".interface.Contract"))
                for target in ("interface.Contract", "module.Impl", "domain.policy.Policy",
                               "repository.Repository", "infrastructure.schema.Row"):
                    self.assertFalse(allowed(source + ".module", f"{sibling}.{target}"))
                    self.assertFalse(allowed(source + ".infrastructure.repository", f"{sibling}.{target}"))
                    self.assertFalse(allowed(f"app.modules.{group}.common.domain.policy", f"{sibling}.{target}"))
        self.assertTrue(allowed("app.usecases.billing_subscription.checkout_status",
                                "app.modules.billing.subscription.interface.BillingSubscriptionModule"))

    def test_owned_relational_schemas(self):
        allowed = checker.modular_import_allowed
        for domain, row in (("auth.identity", "AuthIdentity"), ("auth.credential", "Credential"),
                            ("user.common", "User"), ("api_key", "APIKey")):
            schema = f"app.modules.{domain}.infrastructure.schema"
            repository = f"app.modules.{domain}.infrastructure.repository"
            self.assertTrue(allowed(schema, "app.infrastructure.database.base.Base"))
            self.assertTrue(allowed(repository, f"{schema}.{row}"))
            self.assertFalse(allowed(repository, f"app.models.user.{row}"))
            self.assertFalse(allowed("app.modules.user.profile_photo.infrastructure.repository", f"{schema}.{row}"))
        self.assertFalse(allowed("app.modules.user.profile.infrastructure.repository", "app.modules.notification.inbox.inbox"))
        self.assertFalse(allowed("app.modules.user.profile.infrastructure.repository", "app.modules.auth.identity.infrastructure.schema.AuthIdentity"))

    def test_mail_recipient_is_limited_to_account_mail_workflows(self):
        allowed = checker.modular_import_allowed
        account = "app.modules.user.account.interface"
        for workflow in (
            "account_recovery.request_password_reset",
            "my_account.request_account_deletion_code",
            "my_account.request_password_change_code",
            "registration.resend_verification_email",
        ):
            with self.subTest(workflow=workflow):
                self.assertTrue(allowed(f"app.usecases.{workflow}", f"{account}.MailRecipient"))
                self.assertFalse(allowed(f"app.usecases.{workflow}", f"{account}.UserInfo"))
        self.assertFalse(allowed("app.usecases.sign_in.login", f"{account}.MailRecipient"))
        self.assertFalse(allowed("app.routers.v1.auth.me", f"{account}.MailRecipient"))

    def test_api_key_contracts(self):
        allowed = checker.modular_import_allowed
        self.assertTrue(allowed("app.usecases.request_access.authenticate_api_key", "app.usecases.request_access.principal.Principal"))
        self.assertTrue(allowed("app.usecases.developer_access.create_api_key", "app.modules.api_key.interface.APIKeyInfo"))
        self.assertFalse(allowed("app.modules.api_key.infrastructure.repository", "app.models.api_key.APIKey"))
        self.assertTrue(allowed("app.modules.api_key.infrastructure.repository", "app.modules.api_key.infrastructure.schema.APIKey"))
        self.assertFalse(allowed("app.usecases.sign_in.login", "app.modules.api_key.interface.APIKeyInfo"))
        self.assertFalse(allowed("app.usecases.developer_access.create_api_key", "app.modules.api_key.domain.entity.NewAPIKey"))
        self.assertFalse(allowed("app.modules.api_key.infrastructure.repository", "app.models.user.User"))
        self.assertFalse(allowed("app.modules.api_key.module", "app.modules.user.account.repository.AccountRepository"))

    def test_only_module_contracts_and_owned_adapters(self):
        for module, target in [
            ("app.usecases.sign_in.login", "app.modules.user.account.repository.AccountRepository"),
            ("app.modules.auth.session.module", "app.modules.user.account.interface.AccountModule"),
            ("app.modules.user.account.module", "app.modules.user.account.infrastructure.repository.SqlAccountRepository"),
            ("app.modules.user.account.infrastructure.repository", "app.models.user.Credential"),
            ("app.modules.auth.credential.infrastructure.repository", "app.modules.user.account.repository.AccountRepository"),
            ("app.modules.auth.session.module", "redis.asyncio.Redis"),
            ("app.modules.user.account.module", "sqlite3.connect"),
        ]:
            with self.subTest(module=module, target=target):
                self.assertFalse(checker.modular_import_allowed(module, target))
        self.assertTrue(checker.modular_import_allowed(
            "app.usecases.sign_in.login", "app.modules.user.account.interface.AccountModule"
        ))
