from fastapi import APIRouter, Body, Depends, Header, Request, Response, status

from app.deps import get_current_user
from app.routers.account_http import REFRESH_COOKIE_HEADERS
from app.routers.cookies import clear_refresh_cookies, get_refresh_cookie_value, set_refresh_cookies
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import session
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.session import CsrfTokenResponse, RefreshResponse

router = APIRouter(route_class=AccountRoute)


@router.post(
    "/logout",
    description="Invalidates all refresh sessions for the authenticated user and expires both "
    "refresh cookies. Already-issued access tokens remain valid until their expiry.",
    responses={
        status.HTTP_200_OK: {
            "headers": {
                "Set-Cookie": {
                    "description": "Separate expiry headers for template_refresh_token and "
                    "template_refresh_sid at Path=/.",
                    "schema": {"type": "string"},
                }
            },
        },
    },
)
async def logout(
    response: Response,
    current_user: UserResponse = Depends(get_current_user),
) -> dict[str, str]:
    await session.logout(current_user.id)
    clear_refresh_cookies(response)
    return {"message": "Successfully logged out."}


@router.get(
    "/csrf",
    response_model=CsrfTokenResponse,
    description="Returns the current refresh session's CSRF token. Requires valid refresh "
    "cookies and X-CSRF-Bootstrap: 1. Does not renew the session. Never cache this response.",
)
@errors_from(session.bootstrap_csrf)
async def csrf_token(
    request: Request,
    response: Response,
    x_csrf_bootstrap: str | None = Header(default=None),
) -> CsrfTokenResponse:
    cookie, sid = get_refresh_cookie_value(request)
    response.headers["Cache-Control"] = "no-store"
    return await session.bootstrap_csrf(
        session.CsrfInput(sid, cookie, requested=x_csrf_bootstrap == "1")
    )


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    description="Refreshes the access token and extends the existing refresh session TTL. "
    "The refresh token value is retained. Non-empty JSON fields take precedence over cookies; "
    "user_id can be resolved from the session. Cookie-based requests require X-CSRF-Token "
    "from GET /auth/csrf. Explicit refresh_token and session_id bypass cookie authentication.",
    openapi_extra={
        "parameters": [
            {
                "name": "template_refresh_token",
                "in": "cookie",
                "required": False,
                "schema": {"type": "string"},
            },
            {
                "name": "template_refresh_sid",
                "in": "cookie",
                "required": False,
                "schema": {"type": "string"},
            },
        ]
    },
    responses={
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
@errors_from(session.refresh)
async def refresh_token(
    request: Request,
    response: Response,
    refresh_token: str | None = Body(default=None, embed=True),
    user_id: int | None = Body(default=None, embed=True),
    session_id: str | None = Body(default=None, embed=True),
    x_csrf_token: str | None = Header(default=None),
) -> RefreshResponse:
    cookie_token, cookie_session_id = get_refresh_cookie_value(request)
    result = await session.refresh(
        session.RefreshInput(
            session_id=session_id,
            refresh_token=refresh_token,
            user_id=user_id,
            cookie_session_id=cookie_session_id,
            cookie_token=cookie_token,
            csrf=x_csrf_token,
        )
    )
    response.headers["Cache-Control"] = "no-store"
    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.response.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=result.remember_me,
    )
    return result.response
