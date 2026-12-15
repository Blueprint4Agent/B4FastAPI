from app.common.observability import OperationObserver
from app.injection import inject


@inject
def observe_service(operation: str, *, observer: OperationObserver):
    return observer(operation)
