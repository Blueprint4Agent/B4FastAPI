from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from app.routers.account import EMAIL_PATTERN, UserResponse
from app.routers.account_http import REFRESH_COOKIE_HEADERS, client_ip
from app.routers.cookies import set_refresh_cookies
from app.routers.openapi import error_responses
from app.usecases.sign_in.login import login as login_action


class LoginForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=24)
    remember_me: bool = False


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


router = APIRouter()


@router.post("/token", response_model=LoginResponse, responses=error_responses(login_action))
async def oauth_token_login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    form = LoginForm(
        email=form_data.username,
        password=form_data.password,
        remember_me=False,
    )
    return await login_action(
        email=form.email,
        password=form.password,
        remember_me=form.remember_me,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        **error_responses(login_action),
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
async def login(
    request: Request,
    response: Response,
    form: LoginForm,
):
    result = await login_action(
        email=form.email,
        password=form.password,
        remember_me=form.remember_me,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=form.remember_me,
    )
    return result
