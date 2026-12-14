from functools import wraps

from app.common.exceptions import DomainError
from app.core.error import ServiceException


def operation_failure(failure: type[DomainError]):
    """Keep expected failures intact when an external operation fails unexpectedly."""

    def decorate(operation):
        @wraps(operation)
        async def execute(*args, **kwargs):
            try:
                return await operation(*args, **kwargs)
            except (DomainError, ServiceException):
                raise
            except Exception as error:
                raise failure() from error

        return execute

    return decorate
