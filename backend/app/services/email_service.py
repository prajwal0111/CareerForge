"""Email delivery abstraction supporting local console mode and future SMTP configuration.

In `console` mode (development/test), no external SMTP connection is attempted and
no real credentials are required. In `smtp` mode, real credentials must be supplied
via environment variables (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
`SMTP_FROM_EMAIL`).
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def send_email(*, to_email: str, subject: str, body: str) -> bool:
    """Send an email using the configured backend. Returns True on success."""
    settings = get_settings()
    if settings.email_backend != "smtp":
        logger.info("Email delivery skipped (EMAIL_BACKEND=console) subject=%s", subject)
        return True

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username and settings.smtp_password:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("SMTP send failed: %s", type(exc).__name__)
        return False


def send_verification_email(*, to_email: str, token: str) -> bool:
    body = (
        "Welcome to CareerForge!\n\n"
        "Use the verification token below to verify your email address:\n"
        f"{token}\n\n"
        "If you did not create this account, you can safely ignore this message."
    )
    return send_email(to_email=to_email, subject="Verify your CareerForge email", body=body)


def send_password_reset_email(*, to_email: str, token: str) -> bool:
    body = (
        "A password reset was requested for your CareerForge account.\n\n"
        "Use the reset token below (valid for 30 minutes):\n"
        f"{token}\n\n"
        "If you did not request this, you can safely ignore this message."
    )
    return send_email(to_email=to_email, subject="Reset your CareerForge password", body=body)
