from app.injection import inject
from app.modules.user.account.interface import AccountModule


@inject
async def set_operator_role(
    email: str, role: str, operator: str, *, accounts: AccountModule
) -> tuple[int, str, str]:
    return await accounts.set_operator_role(email, role, operator)
