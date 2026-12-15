from app.infrastructure.observability.interface import DependencyProbe
from app.injection import inject
from app.usecases.contracts.health import ReadinessResponse


@inject
async def get_readiness(*, check_dependencies: DependencyProbe) -> ReadinessResponse:
    results = await check_dependencies()
    checks = {name: result.status for name, result in results.items()}
    status = "ok" if all(result == "ok" for result in checks.values()) else "degraded"
    return ReadinessResponse(status=status, checks=checks)
