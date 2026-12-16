from dataclasses import dataclass
from typing import Literal

MAIL_TASK_NAME = "b4fastapi.mail.send"


MailKind = Literal[
    "signup_verification", "password_reset", "welcome", "account_deletion", "password_change"
]


@dataclass(frozen=True)
class MailJob:
    kind: MailKind
    to_email: str
    user_name: str
    language: str
    link: str
    code: str | None
