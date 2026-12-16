from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config.runtime import trust_proxy_headers


@dataclass(frozen=True, slots=True)
class ClientInfo:
    ip: str
    user_agent: str | None


async def get_client_info(request: Request) -> ClientInfo:
    return ClientInfo(ip=client_ip(request), user_agent=request.headers.get("user-agent"))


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


CurrentClient = Annotated[ClientInfo, Depends(get_client_info)]
