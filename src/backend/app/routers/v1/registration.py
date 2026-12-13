from fastapi import APIRouter, Request

from app.routers.account_http import preferred_language
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import registration
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.registration import (
    ResendVerificationForm,
    ResendVerificationResponse,
    SignupForm,
    VerifyEmailForm,
    VerifyEmailResponse,
)

router = APIRouter(route_class=AccountRoute)


@router.post(
    "/signup",
    response_model=UserResponse,
)
@errors_from(registration.signup)
async def signup(
    request: Request,
    form: SignupForm,
) -> UserResponse:
    return await registration.signup(
        registration.SignupInput(form.email, form.name, form.password, preferred_language(request))
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
)
@errors_from(registration.verify)
async def verify_email(
    request: Request,
    form: VerifyEmailForm,
) -> VerifyEmailResponse:
    user = await registration.verify(
        registration.VerifyInput(form.token, preferred_language(request))
    )
    return VerifyEmailResponse(message="Email verified successfully.", user=user)


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
)
@errors_from(registration.resend)
async def resend_verification_email(
    request: Request,
    form: ResendVerificationForm,
) -> ResendVerificationResponse:
    await registration.resend(registration.ResendInput(form.email, preferred_language(request)))
    return ResendVerificationResponse(
        message="If an unverified account exists, a verification email has been sent.",
    )
