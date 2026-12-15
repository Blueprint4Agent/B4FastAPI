from starlette.types import ASGIApp, Receive, Scope, Send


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
