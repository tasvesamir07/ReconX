import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from app.config import settings

logger = logging.getLogger("reconx.email")


class BaseMailProvider(ABC):
    @abstractmethod
    async def send_mail(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> bool:
        pass


class LocalMailProvider(BaseMailProvider):
    """Local mail provider for development and demos. Stores sent emails in memory and logs them."""

    sent_emails = []

    async def send_mail(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> bool:
        email_record = {
            "from": from_email or settings.EMAIL_FROM,
            "reply_to": reply_to or settings.EMAIL_REPLY_TO or None,
            "to": to_email,
            "subject": subject,
            "text": body_text,
            "html": body_html,
        }
        self.sent_emails.append(email_record)
        logger.info(
            f"[LOCAL EMAIL DISPATCHED] To: {to_email} | Subject: {subject}\n{body_text}\n"
        )
        return True


class ResendMailProvider(BaseMailProvider):
    """Resend API email adapter."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.last_error: Optional[str] = None

    async def send_mail(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> bool:
        import httpx

        self.last_error = None
        url = "https://api.resend.com/emails"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        chosen_from = from_email or settings.EMAIL_FROM
        payload = {
            "from": chosen_from,
            "to": [to_email],
            "subject": subject,
            "text": body_text,
            "html": body_html or body_text,
        }
        effective_reply_to = reply_to or settings.EMAIL_REPLY_TO
        if effective_reply_to:
            payload["reply_to"] = effective_reply_to
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code in (200, 201):
                    return True
                # If a custom sender domain is unverified on Resend, fallback to verified EMAIL_FROM
                if resp.status_code == 403 and chosen_from != settings.EMAIL_FROM:
                    payload["from"] = settings.EMAIL_FROM
                    retry_resp = await client.post(url, headers=headers, json=payload)
                    if retry_resp.status_code in (200, 201):
                        return True
                    self.last_error = f"Resend HTTP {retry_resp.status_code}: {retry_resp.text}"
                    logger.error(f"Failed to send email via Resend: {retry_resp.status_code} {retry_resp.text}")
                    return False
                self.last_error = f"Resend HTTP {resp.status_code}: {resp.text}"
                logger.error(f"Failed to send email via Resend: {resp.status_code} {resp.text}")
                return False
        except Exception as exc:
            self.last_error = str(exc)
            logger.error(f"Exception sending email via Resend: {exc}")
            return False


class SMTPMailProvider(BaseMailProvider):
    """Standard SMTP email adapter (supports Gmail App Passwords, Postmark, Mailgun, etc.)."""

    def _send_sync(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> bool:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = from_email or settings.EMAIL_FROM or settings.SMTP_USER
        msg["To"] = to_email
        effective_reply_to = reply_to or settings.EMAIL_REPLY_TO
        if effective_reply_to:
            msg["Reply-To"] = effective_reply_to
        msg.attach(MIMEText(body_text, "plain", "utf-8"))
        if body_html:
            msg.attach(MIMEText(body_html, "html", "utf-8"))

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(msg["From"], [to_email], msg.as_string())
            return True
        except Exception as exc:
            logger.error(f"Failed to send email via SMTP: {exc}")
            return False

    async def send_mail(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        from_email: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> bool:
        return await asyncio.to_thread(self._send_sync, to_email, subject, body_text, body_html, from_email, reply_to)


def get_mail_provider() -> BaseMailProvider:
    provider = (settings.EMAIL_PROVIDER or "local").strip().lower()
    if provider == "resend" and settings.RESEND_API_KEY:
        return ResendMailProvider(settings.RESEND_API_KEY)
    if provider == "smtp" and settings.SMTP_HOST:
        return SMTPMailProvider()
    return LocalMailProvider()


mail_provider = get_mail_provider()
