import logging
import os
import smtplib
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone

from email.message import EmailMessage

from notifications import CancellationNotice

logger = logging.getLogger("api.mailer")
SMTP_TIMEOUT_SECONDS = 9.0
MAX_GAME_TITLE_LENGTH = 80


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int
    username: str
    password: str
    sender: str


def _smtp_enabled() -> bool:
    return os.getenv("SMTP_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _smtp_settings() -> SMTPSettings:
    host = os.getenv("SMTP_HOST", "").strip()
    port_text = os.getenv("SMTP_PORT", "").strip() or "587"
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", "").strip()

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError("SMTP_PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ValueError("SMTP_PORT is out of range")
    if not host or not sender:
        raise ValueError("SMTP_HOST and SMTP_FROM are required when SMTP is enabled")
    if bool(username) != bool(password):
        raise ValueError("SMTP_USER and SMTP_PASSWORD must be configured together")

    return SMTPSettings(host, port, username, password, sender)


def _safe_game_title(title: str) -> str:
    printable = "".join(" " if unicodedata.category(char).startswith("C") else char for char in title)
    return " ".join(printable.split())[:MAX_GAME_TITLE_LENGTH].rstrip() or "Без назви"


def _masked_email(address: str) -> str:
    local, separator, domain = address.partition("@")
    safe_domain = "".join(char for char in domain if char.isascii() and (char.isalnum() or char in ".-"))
    if not separator or not local or not safe_domain:
        return "***"
    return f"{local[0]}***@{safe_domain}"


def _format_start_time(starts_at: datetime) -> str:
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=timezone.utc)
    return starts_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _send_one(
    recipient: str,
    game_title: str,
    starts_at: datetime,
    reason: str,
) -> None:
    settings = _smtp_settings()
    safe_title = _safe_game_title(game_title)
    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = recipient
    message["Subject"] = f"Скасування гри: {safe_title}"
    message.set_content(
        f"Гру «{safe_title}», заплановану на {_format_start_time(starts_at)}, скасовано.\n" f"Причина: {reason}."
    )

    with smtplib.SMTP(settings.host, settings.port, timeout=SMTP_TIMEOUT_SECONDS) as connection:
        if settings.port == 587:
            connection.starttls()
        if settings.username:
            connection.login(settings.username, settings.password)
        connection.send_message(message)


def send_cancellation_emails(notices: list[CancellationNotice], reason: str) -> None:
    if not _smtp_enabled():
        return

    for notice in notices:
        for recipient in notice.recipient_emails:
            try:
                _send_one(recipient, notice.game_title, notice.starts_at, reason)
            except Exception as exc:
                logger.warning(
                    "SMTP cancellation email failed for %s (%s)",
                    _masked_email(recipient),
                    type(exc).__name__,
                )
