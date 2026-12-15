from dataclasses import dataclass

from app.infrastructure.observability.interface import DependencyProbe
from app.injection import inject


@dataclass(frozen=True, slots=True)
class Readiness:
    status: str
    checks: dict[str, str]


@inject
async def get_readiness(*, check_dependencies: DependencyProbe) -> Readiness:
    results = await check_dependencies()
    checks = {name: result.status for name, result in results.items()}
    status = "ok" if all(result == "ok" for result in checks.values()) else "degraded"
    return Readiness(status=status, checks=checks)
