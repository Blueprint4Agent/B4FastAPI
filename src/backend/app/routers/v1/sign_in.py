from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, Field

from app.http.dependencies.client import CurrentClient
from app.http.dependencies.forms import PasswordForm
from app.http.openapi import error_responses
from app.http.responses.cookies import REFRESH_COOKIE_HEADERS, set_refresh_cookies
from app.routers.common.responses import UserResponse
from app.usecases.account_validation import EMAIL_PATTERN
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
    client: CurrentClient,
    form_data: PasswordForm,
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
        ip=client.ip,
        user_agent=client.user_agent,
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
    client: CurrentClient,
):
    result = await login_action(
        email=form.email,
        password=form.password,
        remember_me=form.remember_me,
        ip=client.ip,
        user_agent=client.user_agent,
    )

    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=form.remember_me,
    )
    return result
