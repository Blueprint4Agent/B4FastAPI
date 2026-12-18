from fastapi import Request


def oauth_callback_uri(request: Request, provider: str) -> str:
    return str(request.url_for("oauth_callback", provider=provider))
