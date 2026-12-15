from app.injection import inject
from app.modules.admin.interface import AdminModule


@inject
async def reset_demo_cache(*, admin: AdminModule) -> None:
    await admin.reset()


@inject
async def require_demo_enabled(*, admin: AdminModule) -> None:
    admin.require_demo()
