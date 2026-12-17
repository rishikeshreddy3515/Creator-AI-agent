from __future__ import annotations

import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import Notification

logger = get_logger("notifier")


class Notifier(ABC):
    @abstractmethod
    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        raise NotImplementedError


class LogNotifier(Notifier):
    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        logger.info("email_notification_logged", to=to_email, subject=subject, body_preview=body[:160])
        return True


class SMTPNotifier(Notifier):
    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        settings = get_settings()
        if not settings.smtp_host:
            logger.warning("smtp_host_missing_fallback_log", to=to_email, subject=subject)
            return LogNotifier().send_email(to_email, subject, body)

        msg = EmailMessage()
        msg["From"] = settings.email_from
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
                server.starttls()
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            logger.info("email_notification_sent", to=to_email, subject=subject)
            return True
        except Exception as exc:
            logger.error("email_notification_failed", to=to_email, error=str(exc))
            return False


def get_notifier() -> Notifier:
    settings = get_settings()
    if settings.notifier_provider == "smtp":
        return SMTPNotifier()
    return LogNotifier()


def create_in_app_notification(
    db: Session,
    creator_id: int,
    kind: str,
    title: str,
    body: str,
    link: str = "/topics",
) -> Notification:
    note = Notification(
        creator_id=creator_id,
        kind=kind,
        title=title,
        body=body,
        link=link,
    )
    db.add(note)
    return note
