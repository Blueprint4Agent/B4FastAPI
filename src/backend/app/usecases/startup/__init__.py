from app.bindings.access import access_policy, accounts, bootstrap_profile
from app.bindings.billing import billing
from app.bindings.inbox import welcome_message
from app.bindings.oauth import provider_names
from app.bindings.session import tokens
from app.bindings.web import public_paths

from .initialize_billing import InitializeBilling, Input as BillingInput


async def initialize_billing() -> bool:
    result = await InitializeBilling(billing).execute(BillingInput())
    return result.enabled


async def initialize() -> dict:
    access_policy().require_bootstrap()
    email, name = bootstrap_profile()
    welcome = welcome_message()
    return await accounts.bootstrap(email, name, welcome.title, welcome.body)


async def client_config(bootstrap_user_id: int | None) -> dict:
    access = access_policy()
    layout, path = public_paths()
    user = (
        await accounts.find_profile(bootstrap_user_id)
        if not access.login and bootstrap_user_id is not None
        else None
    )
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
        "oauth_providers": provider_names() if access.login and access.oauth else [],
        "bootstrap_user": user,
        "bootstrap_access_token": tokens.access_token(subject=str(user["id"]), email=user["email"])
        if user
        else None,
    }
