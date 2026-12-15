from functools import wraps


class DomainError(Exception):
    """Stable application error key without HTTP or transport dependencies."""

    code: str
    public_message: str | None = None

    def __init__(self, **details: int | str | list[str]):
        super().__init__(self.code)
        self.details = details or None


def operation_failure(failure: type[DomainError]):
    """Keep expected failures intact when an external operation fails unexpectedly."""

    def decorate(operation):
        @wraps(operation)
        async def execute(*args, **kwargs):
            try:
                return await operation(*args, **kwargs)
            except DomainError:
                raise
            except Exception as error:
                raise failure() from error

        return execute

    return decorate
