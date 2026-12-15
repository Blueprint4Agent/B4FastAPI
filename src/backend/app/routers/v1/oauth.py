from enum import StrEnum
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.common.logging import get_logger
from app.http.dependencies.client import CurrentClient
from app.http.dependencies.language import AcceptLanguage
from app.http.openapi import error_responses
from app.http.responses.cookies import REFRESH_COOKIE_HEADERS, set_refresh_cookies
from app.injection import inject
from app.usecases.oauth.complete_login import (
    CompleteOAuthLogin,
    Input as CompleteOAuthLoginInput,
    failure_destination,
)
from app.usecases.oauth.list_providers import Input as ListProvidersInput, ListProviders
from app.usecases.oauth.start_login import Input as StartOAuthLoginInput, StartOAuthLogin


class OAuthProvider(StrEnum):
    GOOGLE = "google"
    GITHUB = "github"


class OAuthProviderPublicConfig(BaseModel):
    provider: OAuthProvider
    start_path: str = Field(description="Backend endpoint path to start OAuth login.")


class OAuthProvidersResponse(BaseModel):
    providers: list[OAuthProviderPublicConfig]


OAUTH_ERRORS = ("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID", "OAUTH_PROVIDER_NOT_ENABLED")

router = APIRouter()
logger = get_logger("app.router.oauth")
REDIRECT_HEADERS = {
    "Location": {"description": "Redirect destination", "schema": {"type": "string"}}
}


@router.get(
    "/oauth/providers",
    response_model=OAuthProvidersResponse,
    responses=error_responses(
        "LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID", client_codes=OAUTH_ERRORS
    ),
)
@inject
async def oauth_providers(*, operation: ListProviders) -> OAuthProvidersResponse:
    return OAuthProvidersResponse(
        providers=[
            OAuthProviderPublicConfig(
                provider=OAuthProvider(name), start_path=f"/api/v1/auth/oauth/{name}/start"
            )
            for name in (await operation.execute(ListProvidersInput())).providers
        ]
    )


@router.get(
    "/oauth/{provider}/start",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    responses={
        **error_responses(*OAUTH_ERRORS),
        status.HTTP_307_TEMPORARY_REDIRECT: {"headers": REDIRECT_HEADERS},
    },
)
@inject
async def oauth_start(
    provider: OAuthProvider, request: Request, *, operation: StartOAuthLogin
) -> RedirectResponse:
    redirect_uri = str(request.url_for("oauth_callback", provider=provider.value))
    authorization_url = (
        await operation.execute(
            StartOAuthLoginInput(provider=provider.value, redirect_uri=redirect_uri)
        )
    ).authorization_url
    return RedirectResponse(url=authorization_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)


@router.get(
    "/oauth/{provider}/callback",
    name="oauth_callback",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    responses={
        status.HTTP_307_TEMPORARY_REDIRECT: {
            "description": "Success redirects to the frontend and sets refresh cookies. "
            "Provider/domain failures redirect to the frontend failure path with error query parameters.",
            "headers": {**REDIRECT_HEADERS, **REFRESH_COOKIE_HEADERS},
        }
    },
)
@inject
async def oauth_callback(
    client: CurrentClient,
    language: AcceptLanguage,
    provider: OAuthProvider,
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    *,
    operation: CompleteOAuthLogin,
) -> RedirectResponse:
    # Provider-side errors are returned as a frontend redirect, not raised as API JSON errors.
    if error:
        logger.error(
            "OAuth callback returned provider error (provider=%s, error=%s).", provider, error
        )
        failure_query = urlencode({"error": error})
        failure_url = failure_destination()
        return RedirectResponse(
            url=f"{failure_url}?{failure_query}", status_code=status.HTTP_307_TEMPORARY_REDIRECT
        )

    result = await operation.execute(
        CompleteOAuthLoginInput(
            provider=provider.value,
            code=code or "",
            state=state or "",
            redirect_uri=str(request.url_for("oauth_callback", provider=provider.value)),
            ip=client.ip,
            agent=client.user_agent,
            language=language,
        )
    )

    response = RedirectResponse(
        url=result.destination, status_code=status.HTTP_307_TEMPORARY_REDIRECT
    )
    set_refresh_cookies(
        response=response,
        request=request,
        refresh_token=result.refresh_token,
        refresh_session_id=result.session_id,
        remember_me=True,
    )
    return response
