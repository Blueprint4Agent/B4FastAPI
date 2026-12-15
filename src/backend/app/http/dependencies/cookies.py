from typing import Annotated, NamedTuple

from fastapi import Depends, Request

from app.http.responses.cookies import refresh_cookie_names


class RefreshCookies(NamedTuple):
    token: str | None
    session_id: str | None


def get_refresh_cookie_value(request: Request) -> RefreshCookies:
    token_name, sid_name = refresh_cookie_names()
    return RefreshCookies(request.cookies.get(token_name), request.cookies.get(sid_name))


CurrentRefreshCookies = Annotated[RefreshCookies, Depends(get_refresh_cookie_value)]
