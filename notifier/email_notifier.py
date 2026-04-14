"""
Email notification channel using SMTP.
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from notifier.base import NotifierBase
from config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD

log = logging.getLogger(__name__)


class EmailNotifier(NotifierBase):
    def __init__(self, host=SMTP_HOST, port=SMTP_PORT,
                 user=SMTP_USER, password=SMTP_PASSWORD):
        self.host = host
        self.port = port
        self.user = user
        self.password = password

    def send(self, subject: str, body: str, recipients: list[str]) -> bool:
        if not recipients or not self.user:
            log.warning("Email notifier: missing recipients or SMTP_USER, skipping.")
            return False

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.user
        msg["To"] = ", ".join(recipients)
        msg.attach(MIMEText(body, "html"))

        try:
            with smtplib.SMTP_SSL(self.host, self.port) as server:
                server.login(self.user, self.password)
                server.sendmail(self.user, recipients, msg.as_string())
            log.info("Email sent to %s", recipients)
            return True
        except Exception as e:
            log.error("Failed to send email: %s", e)
            return False
