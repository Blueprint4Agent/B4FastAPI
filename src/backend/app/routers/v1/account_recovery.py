from fastapi import APIRouter, Request

from app.routers.account_http import preferred_language
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import account_recovery
from app.usecases.contracts.account import ResetPasswordResponse
from app.usecases.contracts.account_recovery import (
    ForgotPasswordForm,
    ForgotPasswordResponse,
    ResetPasswordForm,
)

router = APIRouter(route_class=AccountRoute)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
)
@errors_from(account_recovery.request_reset)
async def forgot_password(
    request: Request,
    form: ForgotPasswordForm,
) -> ForgotPasswordResponse:
    await account_recovery.request_reset(
        account_recovery.RequestInput(form.email, preferred_language(request))
    )
    return ForgotPasswordResponse(
        message="If the account exists, a password reset email has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
)
@errors_from(account_recovery.reset)
async def reset_password(
    form: ResetPasswordForm,
) -> ResetPasswordResponse:
    await account_recovery.reset(account_recovery.ResetInput(form.token, form.password))
    return ResetPasswordResponse(message="Password reset completed successfully.")
