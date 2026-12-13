class DomainError(Exception):
    """Stable application error key without HTTP or transport dependencies."""

    code: str

    def __init__(self, **details: int | str | list[str]):
        super().__init__(self.code)
        self.details = details or None
