from dataclasses import dataclass, field

from app.common.usecase import BaseInput, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.session.interface import SessionModule
from app.usecases.contracts.session import CsrfTokenResponse


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    session_id: str | None = field(repr=False)
    token: str | None = field(repr=False)
    requested: bool


@errors("LOGIN_DISABLED", "INVALID_TOKEN", "CSRF_INVALID")
@inject
async def bootstrap_csrf(
    data: Input, *, access: AccessSettings, session: SessionModule
) -> CsrfTokenResponse:
    access.require_login()
    proof = await session.bootstrap_csrf(
        data.session_id or "", data.token, requested=data.requested
    )
    return CsrfTokenResponse(csrf_token=proof)
