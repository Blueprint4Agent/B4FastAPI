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
from app.usecases.oauth.complete_login import complete, failure_destination
from app.usecases.oauth.list_providers import providers as providers_action
from app.usecases.oauth.start_login import start


class OAuthProvider(StrEnum):
    GOOGLE = "google"
    GITHUB = "github"


class OAuthProviderPublicConfig(BaseModel):
    provider: OAuthProvider
    start_path: str = Field(description="Backend endpoint path to start OAuth login.")


class OAuthProvidersResponse(BaseModel):
    providers: list[OAuthProviderPublicConfig]


router = APIRouter()
logger = get_logger("app.router.oauth")
REDIRECT_HEADERS = {
    "Location": {"description": "Redirect destination", "schema": {"type": "string"}}
}


@router.get(
    "/oauth/providers",
    response_model=OAuthProvidersResponse,
    responses=error_responses(providers_action, include=(start,)),
)
async def oauth_providers() -> OAuthProvidersResponse:
    return OAuthProvidersResponse(
        providers=[
            OAuthProviderPublicConfig(
                provider=OAuthProvider(name), start_path=f"/api/v1/auth/oauth/{name}/start"
            )
            for name in providers_action()
        ]
    )


@router.get(
    "/oauth/{provider}/start",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    responses={
        **error_responses(start),
        status.HTTP_307_TEMPORARY_REDIRECT: {"headers": REDIRECT_HEADERS},
    },
)
async def oauth_start(
    provider: OAuthProvider,
    request: Request,
) -> RedirectResponse:
    redirect_uri = str(request.url_for("oauth_callback", provider=provider.value))
    authorization_url = await start(provider=provider.value, redirect_uri=redirect_uri)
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
async def oauth_callback(
    client: CurrentClient,
    language: AcceptLanguage,
    provider: OAuthProvider,
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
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

    result = await complete(
        provider=provider.value,
        code=code or "",
        state=state or "",
        redirect_uri=str(request.url_for("oauth_callback", provider=provider.value)),
        ip=client.ip,
        agent=client.user_agent,
        language=language,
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
