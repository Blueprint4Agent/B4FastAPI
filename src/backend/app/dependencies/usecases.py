"""Wire use cases without opening connections at import time."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.dependencies import get_db
from app.dependencies import modules
from app.infrastructure.transaction import TransactionExecutor
from app.modules.user.exceptions import InvalidRegistration
from app.usecases.change_password import ChangePassword
from app.usecases.clear_account_tokens import ClearAccountTokens
from app.usecases.login import Login
from app.usecases.logout import Logout
from app.usecases.refresh_token import RefreshToken
from app.usecases.register_user import RegisterUser


async def _register_user(db: AsyncSession) -> RegisterUser:
    return RegisterUser(
        modules.user(db),
        modules.credential(db),
        modules.identity(db),
        modules.inbox(db),
        await modules.verification(),
        modules.notification(),
    )


async def _login(db: AsyncSession) -> Login:
    return Login(
        modules.user(db),
        modules.credential(db),
        modules.identity(db),
        await modules.login_attempt(),
        await modules.session(),
    )


async def _change_password(db: AsyncSession) -> ChangePassword:
    return ChangePassword(
        modules.user(db, for_change=True),
        modules.credential(db),
        await modules.verification(),
        await modules.session(),
    )


async def _refresh_token(db: AsyncSession) -> RefreshToken:
    return RefreshToken(modules.user(db), await modules.session())


register_user = TransactionExecutor(get_db, _register_user, integrity_error=InvalidRegistration)
login = TransactionExecutor(get_db, _login)
change_password = TransactionExecutor(get_db, _change_password)
refresh_token = TransactionExecutor(get_db, _refresh_token)


async def logout() -> Logout:
    return Logout(await modules.session())


async def clear_account_tokens() -> ClearAccountTokens:
    return ClearAccountTokens(await modules.session(), await modules.verification())
