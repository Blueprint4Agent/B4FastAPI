from functools import cache

from app.config.runtime import mail_config
from app.infrastructure.mail.interface import MailTransport
from app.infrastructure.mail.smtp import SMTPMailTransport

mail_transport: MailTransport = SMTPMailTransport(mail_config)


@cache
def provide_mail_transport() -> MailTransport:
    return mail_transport
