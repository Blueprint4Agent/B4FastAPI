from typing import Annotated

from fastapi import Depends, Request


def email_language(value: str | None) -> str:
    primary = (value or "en").split(",")[0].strip().lower().split("-")[0]
    return "ko" if primary == "ko" else "en"


async def preferred_language(request: Request) -> str:
    selected = request.headers.get("X-App-Language", "").strip()
    return email_language(selected or request.headers.get("Accept-Language"))


async def app_language(request: Request) -> str:
    return email_language(request.headers.get("X-App-Language"))


async def accept_language(request: Request) -> str:
    return email_language(request.headers.get("Accept-Language"))


PreferredLanguage = Annotated[str, Depends(preferred_language)]
AppLanguage = Annotated[str, Depends(app_language)]
AcceptLanguage = Annotated[str, Depends(accept_language)]
