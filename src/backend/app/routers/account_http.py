from fastapi import Request

from app.config.runtime import trust_proxy_headers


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


def client_ip(request: Request) -> str:
    client_ip = request.client.host if request.client else "unknown"
    if not trust_proxy_headers():
        return client_ip

    x_forwarded_for = request.headers.get("X-Forwarded-For")
    if x_forwarded_for:
        forwarded_ip = x_forwarded_for.split(",")[0].strip()
        if forwarded_ip:
            return forwarded_ip

    x_real_ip = request.headers.get("X-Real-IP")
    if x_real_ip:
        real_ip = x_real_ip.strip()
        if real_ip:
            return real_ip

    return client_ip
