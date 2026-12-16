from app.injection import inject
from app.modules.admin.demo.interface import DemoModule


@inject
async def reset_demo_cache(*, demo: DemoModule) -> None:
    await demo.reset()


@inject
async def require_demo_enabled(*, demo: DemoModule) -> None:
    demo.require_demo()
