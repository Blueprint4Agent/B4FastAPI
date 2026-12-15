from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.session.interface import SessionModule


@errors("LOGIN_DISABLED", "INVALID_TOKEN", "CSRF_INVALID")
@inject
async def bootstrap_csrf(
    *,
    session_id: str | None,
    token: str | None,
    requested: bool,
    access: AccessSettings,
    session: SessionModule,
) -> str:
    access.require_login()
    return await session.bootstrap_csrf(session_id or "", token, requested=requested)
