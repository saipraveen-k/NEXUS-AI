"""Transactional email (verification, password reset, security notices) over SMTP.

Delivery modes:
* ``smtp``: SMTP_HOST and EMAIL_FROM are set; messages are sent.
* ``log``: development and test without SMTP; the message is written to the API log so a
  developer can follow the link. Nothing is reported as sent.
* ``off``: staging or production without SMTP; nothing is sent and callers say so.
"""

import asyncio
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import make_msgid
from typing import Literal

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger("nexus.mail")

DeliveryMode = Literal["smtp", "log", "off"]


@dataclass(frozen=True, slots=True)
class Email:
    to: str
    subject: str
    text: str


# Tests set a list here to capture messages instead of delivering them.
_outbox: list[Email] | None = None


def set_outbox(outbox: list[Email] | None) -> None:
    global _outbox
    _outbox = outbox


def delivery_mode(settings: Settings) -> DeliveryMode:
    if _outbox is not None or (settings.smtp_host and settings.email_from):
        return "smtp"
    if settings.environment in ("development", "test"):
        return "log"
    return "off"


def _send_smtp(settings: Settings, email: Email) -> None:
    if not settings.smtp_host or not settings.email_from:
        raise smtplib.SMTPException("SMTP is not configured")
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = email.to
    message["Subject"] = email.subject
    message["Message-ID"] = make_msgid(domain=settings.email_from.rsplit("@", 1)[-1].strip(">"))
    message.set_content(email.text)
    context = ssl.create_default_context()
    timeout = settings.smtp_timeout_seconds
    smtp: smtplib.SMTP
    if settings.smtp_security == "ssl":
        smtp = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=timeout, context=context
        )
    else:
        smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=timeout)
    with smtp:
        if settings.smtp_security == "starttls":
            smtp.starttls(context=context)
        if settings.smtp_username and settings.smtp_password is not None:
            smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        smtp.send_message(message)


async def send(settings: Settings, email: Email) -> bool:
    """Deliver ``email``. Returns True only if it was handed to the SMTP server."""
    if _outbox is not None:
        _outbox.append(email)
        return True
    mode = delivery_mode(settings)
    if mode == "log":
        logger.warning(
            "mail.not_sent_development",
            note="SMTP is not configured; this email was NOT sent.",
            to=email.to,
            subject=email.subject,
            text=email.text,
        )
        return False
    if mode == "off":
        logger.error("mail.delivery_not_configured", subject=email.subject)
        return False
    try:
        await asyncio.to_thread(_send_smtp, settings, email)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("mail.send_failed", error_type=type(exc).__name__, subject=email.subject)
        return False
    logger.info("mail.sent", subject=email.subject)
    return True
