from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import Field

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.dependencies.cookies import CurrentRefreshCookies
from app.http.openapi import error_responses
from app.http.responses.cookies import (
    REFRESH_COOKIE_HEADERS,
    REFRESH_COOKIE_NAME,
    REFRESH_SID_COOKIE_NAME,
    RefreshSession,
    clear_refresh_cookies,
    with_refresh_cookies,
)
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import MessageResponse, ResponseModel
from app.usecases.session.bootstrap_csrf import BootstrapCsrf, Input as BootstrapCsrfInput
from app.usecases.session.logout import Input as LogoutInput, Logout
from app.usecases.session.refresh_token import Input as RefreshTokenInput, RefreshToken


class CsrfTokenResponse(ResponseModel):
    csrf_token: str = Field(validation_alias="token", repr=False)


class RefreshForm(RequestModel):
    refresh_token: str | None = None
    user_id: int | None = None
    session_id: str | None = None


class RefreshResponse(ResponseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


router = APIRouter()


@router.post(
    "/logout",
    response_model=MessageResponse,
    description="Invalidates all refresh sessions for the authenticated user and expires both "
    "refresh cookies. Already-issued access tokens remain valid until their expiry.",
    responses={
        status.HTTP_200_OK: {
            "headers": {
                "Set-Cookie": {
                    "description": f"Separate expiry headers for {REFRESH_COOKIE_NAME} and "
                    f"{REFRESH_SID_COOKIE_NAME} at Path=/.",
                    "schema": {"type": "string"},
                }
            },
        },
    },
)
@clear_refresh_cookies
@inject
async def logout(current_user: CurrentUser, *, operation: Logout) -> MessageResponse:
    await operation.execute(LogoutInput(current_user.id))
    return MessageResponse(message="Successfully logged out.")


@router.get(
    "/csrf",
    dependencies=[Depends(no_store)],
    response_model=CsrfTokenResponse,
    openapi_extra={
        "security": [{"RefreshTokenCookie": [], "RefreshSessionCookie": []}],
        "parameters": [
            {
                "name": "X-CSRF-Bootstrap",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "enum": ["1"]},
            }
        ],
    },
    description="Returns the current refresh session's CSRF token. Requires valid refresh "
    "cookies and X-CSRF-Bootstrap: 1. Does not renew the session. Never cache this response.",
    responses=error_responses("LOGIN_DISABLED", "INVALID_TOKEN", "CSRF_INVALID"),
)
@inject
async def csrf_token(
    cookies: CurrentRefreshCookies,
    request: Request,
    *,
    operation: BootstrapCsrf,
) -> CsrfTokenResponse:
    output = await operation.execute(
        BootstrapCsrfInput(
            session_id=cookies.session_id,
            token=cookies.token,
            requested=request.headers.get("X-CSRF-Bootstrap") == "1",
        )
    )
    return CsrfTokenResponse.model_validate(output)


@router.post(
    "/refresh",
    dependencies=[Depends(no_store)],
    response_model=RefreshResponse,
    description="Refreshes the access token and extends the existing refresh session TTL. "
    "The refresh token value is retained. Non-empty JSON fields take precedence over cookies; "
    "user_id can be resolved from the session. Cookie-based requests require X-CSRF-Token "
    "from GET /auth/csrf. Explicit refresh_token and session_id bypass cookie authentication.",
    openapi_extra={
        "parameters": [
            {
                "name": REFRESH_COOKIE_NAME,
                "in": "cookie",
                "required": False,
                "schema": {"type": "string"},
            },
            {
                "name": REFRESH_SID_COOKIE_NAME,
                "in": "cookie",
                "required": False,
                "schema": {"type": "string"},
            },
        ]
    },
    responses={
        **error_responses("LOGIN_DISABLED", "CSRF_INVALID", "INVALID_TOKEN", "USER_NOT_FOUND"),
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
@with_refresh_cookies
@inject
async def refresh_token(
    cookies: CurrentRefreshCookies,
    form: RefreshForm | None = None,
    x_csrf_token: str | None = Header(default=None),
    *,
    operation: RefreshToken,
) -> RefreshSession:
    form = form or RefreshForm()
    return await operation.execute(
        RefreshTokenInput(
            session_id=form.session_id,
            refresh_token=form.refresh_token,
            user_id=form.user_id,
            cookie_session_id=cookies.session_id,
            cookie_token=cookies.token,
            csrf=x_csrf_token,
        )
    )
