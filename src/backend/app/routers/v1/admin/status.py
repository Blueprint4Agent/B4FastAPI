from fastapi import APIRouter, Response

from app.http.dependencies.authentication import AdminUser
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.v1.admin.responses import AdminStatusResponse
from app.usecases.admin.status import GetStatus, Input as GetStatusInput

router = APIRouter()


@router.get(
    "/status",
    response_model=AdminStatusResponse,
    responses=error_responses("ADMIN_STATUS_FAILED"),
)
@observe_service("admin.status")
@inject
async def status(response: Response, current_user: AdminUser, *, operation: GetStatus):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(GetStatusInput())).result
