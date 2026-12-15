from app.bindings.access import access_policy
from app.bindings.oauth import provider_names
from app.config.runtime import session_config
from app.modules.admin.domain.policy import StatusPolicy
from app.modules.admin.domain.ports import DemoCache, StatusProbe
from app.modules.admin.infrastructure.alias import DemoAlias
from app.modules.admin.infrastructure.cache import AdminDemoSnapshots
from app.modules.admin.infrastructure.status import SystemProbe
from app.modules.admin.interface import AdminModule
from app.modules.admin.module import AdminModuleImpl

snapshots: DemoCache = AdminDemoSnapshots()
probe: StatusProbe = SystemProbe()


def admin_module() -> AdminModule:
    access = access_policy()
    return AdminModuleImpl(
        probe,
        snapshots,
        DemoAlias(session_config.SECRET_KEY),
        lambda: access_policy().demo,
        StatusPolicy(
            mode=access.mode,
            login=access.login,
            email=access.email,
            oauth=access.oauth,
            configured=access.billing,
            providers=provider_names,
        ),
    )
