from app.injection import inject
from app.modules.user.interface import AccountModule


@inject
async def role_stats(*, accounts: AccountModule) -> dict:
    return await accounts.role_stats()
