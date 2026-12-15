from app.common.observability import OperationObserver
from app.infrastructure.observability.service import observe_service


def provide_operation_observer() -> OperationObserver:
    return observe_service
