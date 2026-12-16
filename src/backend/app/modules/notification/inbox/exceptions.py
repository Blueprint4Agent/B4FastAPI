from app.common.exceptions import DomainError


class InboxItemNotFound(DomainError):
    code = "INBOX_NOT_FOUND"
