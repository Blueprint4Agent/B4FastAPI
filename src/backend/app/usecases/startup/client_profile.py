from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.infrastructure.application.interface import ApplicationInfo
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.oauth.interface import OAuthSettings
from app.modules.session.interface import SessionModule
from app.modules.user.interface import AccountModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict | None


class ClientProfile(BaseUseCase[Input, Output]):
    def __init__(
        self, accounts: AccountModule, identities: IdentityModule, credentials: CredentialModule
    ):
        self._accounts = accounts
        self._identities = identities
        self._credentials = credentials

    @transactional
    async def execute(self, data: Input) -> Output:
        profile = await self._accounts.find_profile(data.user_id)
        if profile is None:
            return Output(None)
        return Output(
            dict(
                profile,
                has_password=await self._credentials.has_password(data.user_id),
                oauth_providers=await self._identities.connected_providers(data.user_id),
            )
        )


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
        output = await transactions.execute(operation, Input(bootstrap_user_id))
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
