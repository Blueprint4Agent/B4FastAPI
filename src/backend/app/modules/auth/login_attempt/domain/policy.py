from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class LoginAttemptPolicy:
    limit: int

    def remaining(self, failures: int) -> int:
        return max(0, self.limit - failures)


class AttemptLimit(Protocol):
    def remaining(self, failures: int) -> int: ...
