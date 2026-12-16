from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Thread:
    id: int
    user_id: int
    subject: str
    status: str
    created_at: datetime
    updated_at: datetime
