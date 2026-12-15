from fastapi import APIRouter, Body, Depends, Header, Request, Response, status
from pydantic import BaseModel

from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.account_http import REFRESH_COOKIE_HEADERS
from app.routers.cookies import clear_refresh_cookies, get_refresh_cookie_value, set_refresh_cookies
from app.routers.openapi import error_responses
from app.usecases.session.bootstrap_csrf import bootstrap_csrf
from app.usecases.session.logout import logout as logout_action
from app.usecases.session.refresh_token import refresh


class CsrfTokenResponse(BaseModel):
    csrf_token: str


class RefreshResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


router = APIRouter()


@router.post(
    "/logout",
    description="Invalidates all refresh sessions for the authenticated user and expires both "
    "refresh cookies. Already-issued access tokens remain valid until their expiry.",
    responses={
        **error_responses(auth="user"),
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
    await logout_action(current_user.id)
    clear_refresh_cookies(response)
    return {"message": "Successfully logged out."}


@router.get(
    "/csrf",
    response_model=CsrfTokenResponse,
    description="Returns the current refresh session's CSRF token. Requires valid refresh "
    "cookies and X-CSRF-Bootstrap: 1. Does not renew the session. Never cache this response.",
    responses=error_responses(bootstrap_csrf),
)
async def csrf_token(
    request: Request,
    response: Response,
    x_csrf_bootstrap: str | None = Header(default=None),
) -> CsrfTokenResponse:
    cookie, sid = get_refresh_cookie_value(request)
    response.headers["Cache-Control"] = "no-store"
    proof = await bootstrap_csrf(session_id=sid, token=cookie, requested=x_csrf_bootstrap == "1")
    return CsrfTokenResponse(csrf_token=proof)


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
        **error_responses(refresh),
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
async def refresh_token(
    request: Request,
    response: Response,
    refresh_token: str | None = Body(default=None, embed=True),
    user_id: int | None = Body(default=None, embed=True),
    session_id: str | None = Body(default=None, embed=True),
    x_csrf_token: str | None = Header(default=None),
):
    cookie_token, cookie_session_id = get_refresh_cookie_value(request)
    result = await refresh(
        session_id=session_id,
        refresh_token=refresh_token,
        user_id=user_id,
        cookie_session_id=cookie_session_id,
        cookie_token=cookie_token,
        csrf=x_csrf_token,
    )
    response.headers["Cache-Control"] = "no-store"
    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=result.remember_me,
    )
    return result
