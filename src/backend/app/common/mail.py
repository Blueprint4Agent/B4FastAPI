from app.common.config.runtime import mail_config
from app.infrastructure.mail.interface import MailTransport
from app.infrastructure.mail.smtp import SMTPMailTransport

mail_transport: MailTransport = SMTPMailTransport(mail_config)
