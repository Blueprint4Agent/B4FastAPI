import logging
from time import perf_counter

from fastapi import Request, status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.common.logging import access_logger, error_location


class PrefixPathMiddleware:
    """Restore a prefix stripped by the reverse proxy for correct absolute redirects.

    ASGI root_path alone does not restore scope.path in a raw Uvicorn deployment.
    All upstream requests must therefore arrive without the public prefix.
    """

    def __init__(self, app: ASGIApp, base_path: str) -> None:
        self.app = app
        self.base_path = base_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.base_path and scope["type"] in {"http", "websocket"}:
            scope = dict(scope)
            scope["path"] = self.base_path + scope["path"]
            if "raw_path" in scope:
                scope["raw_path"] = self.base_path.encode() + scope["raw_path"]
        await self.app(scope, receive, send)


_SECURITY_ERROR_CODES = {
    "INVALID_CREDENTIALS",
    "INVALID_TOKEN",
    "ACCOUNT_LOCKED",
    "INSUFFICIENT_ROLE",
    "OAUTH_IDENTITY_CONFLICT",
    "OAUTH_PROVIDER_ERROR",
    "API_KEY_INVALID",
    "API_KEY_USER_MISMATCH",
}


def _request_level(status_code: int, *, error_code: str) -> int:
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        return logging.ERROR
    if error_code in _SECURITY_ERROR_CODES or status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        return logging.WARNING
    return logging.INFO


def set_request_error(scope: Scope, code: str, exc: Exception) -> None:
    """Keep only the public code and, in debug mode, the innermost application location."""
    state = scope.setdefault("state", {})
    state["error_code"] = code
    if access_logger.isEnabledFor(logging.DEBUG):
        state["error_location"] = error_location(exc)


class RequestLoggingMiddleware:
    """Record time to response headers, without reading bodies or waiting for SSE."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        responded = False

        def record(status_code: int) -> None:
            route = scope.get("route")
            path = getattr(route, "path_format", "<unmatched>")
            if path == "/metrics":
                return
            state = scope.get("state", {})
            error_code = state.get("error_code", "")
            # Provider failures return a redirect. Never log their supplied error string.
            if (
                status_code == 307
                and not error_code
                and getattr(route, "name", None) == "oauth_callback"
                and Request(scope).query_params.get("error")
            ):
                error_code = "OAUTH_PROVIDER_ERROR"
            location = state.get("error_location", "")
            method = scope["method"]
            duration = round((perf_counter() - started) * 1000, 2)
            access_logger.log(
                _request_level(status_code, error_code=error_code),
                "%s %s %d %.2fms%s%s",
                method,
                path,
                status_code,
                duration,
                f" {error_code}" if error_code else "",
                f" {location}" if location else "",
                extra={
                    "http_method": method,
                    "http_route": path,
                    "http_status": status_code,
                    "endpoint": getattr(route, "name", ""),
                    "duration_ms": duration,
                    "error_code": error_code,
                    "error_location": location,
                },
            )

        async def send_response(message: Message) -> None:
            nonlocal responded
            if message["type"] == "http.response.start":
                responded = True
                record(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        except Exception as exc:
            if not responded:
                set_request_error(scope, "INTERNAL_ERROR", exc)
                record(500)
            raise
