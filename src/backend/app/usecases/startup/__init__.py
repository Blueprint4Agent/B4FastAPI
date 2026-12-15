from app.common.transaction import Transactions
from app.infrastructure.application.interface import ApplicationInfo
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.oauth.interface import OAuthSettings
from app.modules.session.interface import SessionModule

from .bootstrap import BootstrapAccount, Input as BootstrapInput
from .client_profile import ClientProfile, Input as ClientProfileInput
from .initialize_billing import InitializeBilling, Input as BillingInput


@inject
async def initialize_billing(*, operation: InitializeBilling) -> bool:
    result = await operation.execute(BillingInput())
    return result.enabled


@inject
async def initialize(
    *,
    operation: BootstrapAccount,
    transactions: Transactions,
    access: AccessSettings,
    application: ApplicationInfo,
) -> dict:
    access.require_bootstrap()
    email, name = application.bootstrap_profile()
    output = await transactions.execute(operation, BootstrapInput(email, name))
    return output.result


@inject
async def client_config(
    bootstrap_user_id: int | None,
    *,
    operation: ClientProfile,
    transactions: Transactions,
    access: AccessSettings,
    settings: OAuthSettings,
    application: ApplicationInfo,
    session: SessionModule,
) -> dict:
    layout, path = application.public_paths()
    user = None
    if not access.login and bootstrap_user_id is not None:
        output = await transactions.execute(operation, ClientProfileInput(bootstrap_user_id))
        user = output.result
    return {
        "api_base_path": "/api/v1",
        "app_mode": access.mode,
        "app_layout": layout,
        "demo_enabled": access.demo,
        "login_enabled": access.login,
        "frontend_base_path": path,
        "email_enabled": access.email,
        "oauth_enabled": access.login and access.oauth,
        "billing_enabled": access.billing,
        "oauth_providers": settings.provider_names() if access.login and access.oauth else [],
        "bootstrap_user": user,
        "bootstrap_access_token": session.issue_access_token(user["id"], user["email"])
        if user
        else None,
    }
