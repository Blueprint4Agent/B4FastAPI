from app.injection import inject
from app.modules.user.directory.interface import DirectoryModule


@inject
async def set_operator_role(
    email: str, role: str, operator: str, *, directory: DirectoryModule
) -> tuple[int, str, str]:
    return await directory.set_operator_role(email, role, operator)
