from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from app.http.dependencies.client import CurrentClient
from app.http.dependencies.forms import PasswordForm, validate_password_form
from app.http.openapi import error_responses
from app.http.responses.cookies import REFRESH_COOKIE_HEADERS, set_refresh_cookies
from app.injection import inject
from app.routers.common.requests import EmailInput, PasswordInput, RequestModel
from app.routers.common.responses import UserResponse
from app.usecases.sign_in.login import Input as LoginInput, Login


class LoginForm(RequestModel):
    email: EmailInput
    password: PasswordInput
    remember_me: bool = False


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


LOGIN_ERRORS = ("LOGIN_DISABLED", "INVALID_CREDENTIALS", "EMAIL_NOT_VERIFIED", "ACCOUNT_LOCKED")

router = APIRouter()


@router.post("/token", response_model=LoginResponse, responses=error_responses(*LOGIN_ERRORS))
@inject
async def oauth_token_login(client: CurrentClient, form_data: PasswordForm, *, operation: Login):
    form = validate_password_form(LoginForm, form_data)
    return await operation.execute(
        LoginInput(
            email=form.email,
            password=form.password,
            remember_me=form.remember_me,
            ip=client.ip,
            user_agent=client.user_agent,
        )
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        **error_responses(*LOGIN_ERRORS),
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
@inject
async def login(
    request: Request,
    response: Response,
    form: LoginForm,
    client: CurrentClient,
    *,
    operation: Login,
):
    result = await operation.execute(
        LoginInput(
            email=form.email,
            password=form.password,
            remember_me=form.remember_me,
            ip=client.ip,
            user_agent=client.user_agent,
        )
    )

    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=form.remember_me,
    )
    return result
