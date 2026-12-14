from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.bindings.web import client_ip
from app.routers.account_http import REFRESH_COOKIE_HEADERS
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import sign_in
from app.usecases.contracts.sign_in import LoginForm, LoginResponse
from app.utils.cookies import set_refresh_cookies

router = APIRouter(route_class=AccountRoute)


@router.post(
    "/token",
    response_model=LoginResponse,
)
@errors_from(sign_in.login)
async def oauth_token_login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
) -> LoginResponse:
    form = LoginForm(
        email=form_data.username,
        password=form_data.password,
        remember_me=False,
    )
    result = await sign_in.login(
        sign_in.LoginInput(
            form=form, ip=client_ip(request), user_agent=request.headers.get("user-agent")
        )
    )
    return result.response


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        status.HTTP_200_OK: {"headers": REFRESH_COOKIE_HEADERS},
    },
)
@errors_from(sign_in.login)
async def login(
    request: Request,
    response: Response,
    form: LoginForm,
) -> LoginResponse:
    result = await sign_in.login(
        sign_in.LoginInput(
            form=form, ip=client_ip(request), user_agent=request.headers.get("user-agent")
        )
    )

    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.response.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=form.remember_me,
    )
    return result.response
