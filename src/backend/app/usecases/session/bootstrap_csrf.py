from dataclasses import dataclass, field

from app.bindings.access import access_policy
from app.bindings.session import session
from app.common.usecase import BaseInput, errors
from app.usecases.contracts.session import CsrfTokenResponse


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    session_id: str | None = field(repr=False)
    token: str | None = field(repr=False)
    requested: bool


@errors("LOGIN_DISABLED", "INVALID_TOKEN", "CSRF_INVALID")
async def bootstrap_csrf(data: Input) -> CsrfTokenResponse:
    access_policy().require_login()
    proof = await session.bootstrap_csrf(
        data.session_id or "", data.token, requested=data.requested
    )
    return CsrfTokenResponse(csrf_token=proof)
