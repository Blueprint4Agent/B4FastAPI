from fastapi import Request

from app.common.config.runtime import application_config


def public_paths() -> tuple[str, str]:
    return application_config.APP_LAYOUT, application_config.APP_BASE_PATH


def client_ip(request: Request) -> str:
    client_ip = request.client.host if request.client else "unknown"
    if not application_config.TRUST_PROXY_HEADERS:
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
