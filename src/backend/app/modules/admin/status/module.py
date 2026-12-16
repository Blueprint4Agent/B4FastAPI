from app.common.health import StatusProbe
from app.modules.admin.common.interface import AdminStatus

from .domain.policy import StatusReport
from .interface import StatusModule


class StatusModuleImpl(StatusModule):
    def __init__(self, probe: StatusProbe, policy: StatusReport):
        self._probe = probe
        self._policy = policy

    async def observe(self) -> dict:
        return await self._probe.read(email_enabled=self._policy.email)

    def report(self, observed: dict, billing: dict, *, enabled: bool, live: bool) -> AdminStatus:
        checks = {**observed["integration_checks"], "billing": billing}
        return self._policy.report(
            {**observed, "integration_checks": checks}, enabled=enabled, live=live
        )
