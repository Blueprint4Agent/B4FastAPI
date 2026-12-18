from fastapi import APIRouter, Depends

from app.http.dependencies.authentication import AdminUser
from app.http.dependencies.cache import no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.v1.admin.responses import AdminStatusResponse
from app.usecases.admin.status import GetStatus, Input as GetStatusInput

router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/status",
    response_model=AdminStatusResponse,
    responses=error_responses("ADMIN_STATUS_FAILED"),
)
@inject
async def status(current_user: AdminUser, *, operation: GetStatus) -> AdminStatusResponse:
    output = await operation.execute(GetStatusInput())
    return AdminStatusResponse.model_validate(output.result)
