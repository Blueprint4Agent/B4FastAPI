from app.common.exceptions import DomainError, InvalidField


class InquiryError(DomainError):
    pass


class InquiryNotFound(InquiryError):
    code = "INQUIRY_NOT_FOUND"


class InquiryClosed(InquiryError):
    code = "INQUIRY_CLOSED"


class ThreadFull(InquiryError):
    code = "INQUIRY_THREAD_FULL"


class InvalidInquirySubject(InvalidField):
    field = "subject"


class InvalidInquiryBody(InvalidField):
    field = "body"
