import hashlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import wraps
from inspect import Parameter, signature
from typing import Protocol, TypeVar

from fastapi import Request, Response
from fastapi.responses import RedirectResponse

from app.config.runtime import cookie_lifetime, cookie_path

REFRESH_COOKIE_NAME = "template_refresh_token"
REFRESH_SID_COOKIE_NAME = "template_refresh_sid"


def refresh_cookie_names() -> tuple[str, str]:
    # Root keeps existing names. Prefix-specific names also avoid collisions with a root app.
    base_path = cookie_path().rstrip("/")
    suffix = "_" + hashlib.sha256(base_path.encode()).hexdigest()[:16] if base_path else ""
    return REFRESH_COOKIE_NAME + suffix, REFRESH_SID_COOKIE_NAME + suffix


REFRESH_COOKIE_HEADERS = {
    "Set-Cookie": {
        "description": f"Two separate Set-Cookie headers: {REFRESH_COOKIE_NAME} and "
        f"{REFRESH_SID_COOKIE_NAME}; HttpOnly, Path=/; HTTPS uses Secure and SameSite=None, "
        "HTTP uses SameSite=Lax. Persistent expiry is set only with remember_me=true.",
        "schema": {"type": "string"},
    }
}


def _is_https_request(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    if forwarded_proto:
        first_proto = forwarded_proto.split(",")[0].strip().lower()
        if first_proto == "https":
            return True
    return request.url.scheme == "https"


def set_refresh_cookies(
    response: Response,
    request: Request,
    refresh_token: str,
    refresh_session_id: str,
    remember_me: bool = True,
) -> None:
    secure = _is_https_request(request)
    cookie_params = {
        "httponly": True,
        "secure": secure,
        "samesite": "none" if secure else "lax",
        "path": cookie_path(),
    }

    if remember_me:
        ttl_seconds = cookie_lifetime()
        cookie_params["max_age"] = ttl_seconds
        cookie_params["expires"] = ttl_seconds

    token_name, sid_name = refresh_cookie_names()
    response.set_cookie(token_name, refresh_token, **cookie_params)
    response.set_cookie(sid_name, refresh_session_id, **cookie_params)


class RefreshSession(Protocol):
    @property
    def refresh_token(self) -> str: ...

    @property
    def session_id(self) -> str: ...

    @property
    def remember_me(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class RefreshRedirect:
    response: RedirectResponse
    session: RefreshSession


def with_refresh_cookies(
    handler: Callable[..., Awaitable[RefreshSession | RefreshRedirect | RedirectResponse]],
) -> Callable[..., Awaitable[RefreshSession | RedirectResponse]]:
    """Attach cookies to a successful JSON result or the actual OAuth redirect."""
    public = signature(handler)
    # FastAPI supplies these by keyword. Reuse any the handler already needs.
    extra = [
        Parameter(name, Parameter.KEYWORD_ONLY, annotation=annotation)
        for name, annotation in (("request", Request), ("response", Response))
        if name not in public.parameters
    ]

    @wraps(handler)
    async def run(**kwargs) -> RefreshSession | RedirectResponse:
        request = kwargs["request"]
        response = kwargs["response"]
        for param in extra:
            del kwargs[param.name]
        result = await handler(**kwargs)
        if isinstance(result, RedirectResponse):
            return result  # Provider failure, no session issued.
        if isinstance(result, RefreshRedirect):
            response, session = result.response, result.session
            result = response
        else:
            session = result
        set_refresh_cookies(
            response, request, session.refresh_token, session.session_id, session.remember_me
        )
        return result

    run.__signature__ = public.replace(parameters=[*public.parameters.values(), *extra])
    return run


Result = TypeVar("Result")


def clear_refresh_cookies(
    handler: Callable[..., Awaitable[Result]],
) -> Callable[..., Awaitable[Result]]:
    """Expire both cookies after logout or account deletion succeeds."""
    public = signature(handler)

    @wraps(handler)
    async def run(*args, response: Response, **kwargs) -> Result:
        result = await handler(*args, **kwargs)
        for name in refresh_cookie_names():
            response.delete_cookie(name, path=cookie_path())
        return result

    run.__signature__ = public.replace(
        parameters=[
            *public.parameters.values(),
            Parameter("response", Parameter.KEYWORD_ONLY, annotation=Response),
        ]
    )
    return run
