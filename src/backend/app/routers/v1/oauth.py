from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import RedirectResponse

from app.bindings.web import client_ip
from app.core.observability.logging import get_logger
from app.routers.account_http import REFRESH_COOKIE_HEADERS, email_language
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import oauth
from app.usecases.contracts.oauth import OAuthProvider, OAuthProvidersResponse
from app.utils.cookies import set_refresh_cookies

router = APIRouter(route_class=AccountRoute)
logger = get_logger("app.router.oauth")
REDIRECT_HEADERS = {
    "Location": {"description": "Redirect destination", "schema": {"type": "string"}}
}


@router.get(
    "/oauth/providers",
    response_model=OAuthProvidersResponse,
)
@errors_from(oauth.providers)
async def oauth_providers() -> OAuthProvidersResponse:
    return oauth.providers()


@router.get(
    "/oauth/{provider}/start",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    responses={
        status.HTTP_307_TEMPORARY_REDIRECT: {"headers": REDIRECT_HEADERS},
    },
)
@errors_from(oauth.start)
async def oauth_start(
    provider: OAuthProvider,
    request: Request,
) -> RedirectResponse:
    redirect_uri = str(request.url_for("oauth_callback", provider=provider.value))
    authorization_url = await oauth.start(oauth.StartInput(provider.value, redirect_uri))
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
        failure_url = oauth.failure_destination()
        return RedirectResponse(
            url=f"{failure_url}?{failure_query}", status_code=status.HTTP_307_TEMPORARY_REDIRECT
        )

    result = await oauth.complete(
        oauth.CallbackInput(
            provider=provider.value,
            code=code or "",
            state=state or "",
            redirect_uri=str(request.url_for("oauth_callback", provider=provider.value)),
            ip=client_ip(request),
            agent=request.headers.get("user-agent"),
            language=email_language(request.headers.get("accept-language")),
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
