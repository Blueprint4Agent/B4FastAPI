from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Notice:
    key: str
    kind: str
    email: str = field(repr=False)
    language: str = "en"
    name: str = field(default="", repr=False)
    plan: str = ""

    def __post_init__(self) -> None:
        if self.kind not in {"account_deleted", "subscription_started", "plan_changed"}:
            raise ValueError("Unsupported lifecycle notification.")

    def recipient(self) -> dict[str, str]:
        data = {"email": self.email, "language": self.language}
        if self.kind != "account_deleted":
            data.update(name=self.name, plan=self.plan)
        return data


@dataclass(frozen=True, slots=True)
class DeliveryClaim:
    id: str
    kind: str
    attempts: int
    lease: str
    payload: str = field(repr=False)
