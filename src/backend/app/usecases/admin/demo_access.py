from app.common.usecase import errors
from app.injection import inject
from app.modules.admin.interface import AdminModule


@inject
async def reset_demo_cache(*, admin: AdminModule) -> None:
    await admin.reset()


@errors("ADMIN_DEMO_DISABLED")
@inject
async def require_demo_enabled(*, admin: AdminModule) -> None:
    admin.require_demo()
