from typing import Literal

CodePurpose = Literal["account_delete", "password_change"]


class EmailCodePolicy:
    TTL_SECONDS = 600
    COOLDOWN_SECONDS = 30
    REQUEST_LIMIT = 5
    REQUEST_WINDOW_SECONDS = 3600
    ATTEMPT_LIMIT = 5
    FAILURE_WINDOW_SECONDS = 600

    @classmethod
    def attempts_exhausted(cls, failures: int) -> bool:
        return failures >= cls.ATTEMPT_LIMIT

    @classmethod
    def requests_exhausted(cls, requests: int) -> bool:
        return requests >= cls.REQUEST_LIMIT
