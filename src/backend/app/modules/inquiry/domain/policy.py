from ..exceptions import InquiryClosed, ThreadFull
from .entity import Thread


class InquiryPolicy:
    MAX_MESSAGES = 200

    @staticmethod
    def owner_filter(user_id: int, role: str) -> int | None:
        return None if role == "admin" else user_id

    @classmethod
    def check_reply(cls, thread: Thread, message_count: int) -> None:
        if thread.status == "closed":
            raise InquiryClosed()
        if message_count >= cls.MAX_MESSAGES:
            raise ThreadFull()

    @staticmethod
    def action_path(inquiry_id: int, *, owner: bool) -> str:
        if owner:
            return f"/settings?section=support&inquiry={inquiry_id}"
        return f"/admin/inquiries?inquiry={inquiry_id}"
