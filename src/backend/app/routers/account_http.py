from fastapi import Request


def email_language(value: str | None) -> str:
    primary = (value or "en").split(",")[0].strip().lower().split("-")[0]
    return "ko" if primary == "ko" else "en"


def preferred_language(request: Request) -> str:
    app_language = request.headers.get("X-App-Language", "").strip()
    return email_language(app_language or request.headers.get("Accept-Language"))


REFRESH_COOKIE_HEADERS = {
    "Set-Cookie": {
        "description": "Two separate Set-Cookie headers: template_refresh_token and "
        "template_refresh_sid; HttpOnly, Path=/; HTTPS uses Secure and SameSite=None, "
        "HTTP uses SameSite=Lax. Persistent expiry is set only with remember_me=true.",
        "schema": {"type": "string"},
    }
}
