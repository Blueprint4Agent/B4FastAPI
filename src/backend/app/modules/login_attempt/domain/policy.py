from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoginAttemptPolicy:
    limit: int

    def remaining(self, failures: int) -> int:
        return max(0, self.limit - failures)
