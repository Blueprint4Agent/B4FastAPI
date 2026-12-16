from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Message:
    kind: str
    title: str
    body: str
    action_path: str | None

    @classmethod
    def create(cls, kind: str, title: str, body: str, action_path: str | None) -> "Message":
        if action_path and (not action_path.startswith("/") or action_path.startswith("//")):
            raise ValueError("Inbox actions must be application-relative paths.")
        return cls(kind, title[:160], body[:2000], action_path)
