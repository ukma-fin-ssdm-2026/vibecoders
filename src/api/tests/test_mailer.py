import logging
import smtplib
from datetime import datetime

import mailer
import pytest
from notifications import CancellationNotice


def notice(title="Прокляття Страда\r\nX-Injected: true", recipients=("player.secret@example.test",)):
    return CancellationNotice(
        game_title=title,
        starts_at=datetime(2026, 10, 10, 18, 0),
        recipient_user_ids=("user_2",),
        recipient_emails=recipients,
    )


def configure_smtp(monkeypatch):
    monkeypatch.setenv("SMTP_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "smtp-user")
    monkeypatch.setenv("SMTP_PASSWORD", "smtp-password")
    monkeypatch.setenv("SMTP_FROM", "games@example.test")


@pytest.mark.requirement("FR-011")
def test_send_cancellation_email_uses_starttls_and_sanitizes_subject(monkeypatch):
    configure_smtp(monkeypatch)
    sent_messages = []
    connections = []

    class SMTPStub:
        def __init__(self, host, port, timeout):
            self.host = host
            self.port = port
            self.timeout = timeout
            self.started_tls = False
            self.login_args = None
            connections.append(self)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self):
            self.started_tls = True

        def login(self, username, password):
            self.login_args = username, password

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setattr(mailer.smtplib, "SMTP", SMTPStub)

    mailer.send_cancellation_emails([notice()], "Гру скасовано майстром")

    assert len(sent_messages) == 1
    message = sent_messages[0]
    assert message["To"] == "player.secret@example.test"
    assert message["From"] == "games@example.test"
    assert "\r" not in str(message["Subject"])
    assert "\n" not in str(message["Subject"])
    assert "X-Injected:" in str(message["Subject"])
    assert len(message.get_all("Subject")) == 1
    assert message.get("X-Injected") is None
    assert "2026-10-10 18:00 UTC" in message.get_content()
    assert "Причина: Гру скасовано майстром." in message.get_content()
    assert len(connections) == 1
    assert (connections[0].host, connections[0].port, connections[0].timeout) == (
        "smtp.example.test",
        587,
        9.0,
    )
    assert connections[0].started_tls is True
    assert connections[0].login_args == ("smtp-user", "smtp-password")


@pytest.mark.requirement("FR-011")
def test_disabled_smtp_does_not_open_connection(monkeypatch):
    monkeypatch.setenv("SMTP_ENABLED", "false")

    def fail_if_connected(*args, **kwargs):
        raise AssertionError("SMTP must stay disabled")

    monkeypatch.setattr(mailer.smtplib, "SMTP", fail_if_connected)

    mailer.send_cancellation_emails([notice()], "Гру скасовано")


@pytest.mark.requirement("FR-011")
def test_smtp_failure_logs_only_masked_email(monkeypatch, caplog):
    configure_smtp(monkeypatch)

    class SMTPStub:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self):
            pass

        def login(self, username, password):
            pass

        def send_message(self, message):
            raise smtplib.SMTPException("failure for player.secret@example.test smtp-password")

    monkeypatch.setattr(mailer.smtplib, "SMTP", SMTPStub)

    with caplog.at_level(logging.WARNING, logger="api.mailer"):
        mailer.send_cancellation_emails([notice()], "Гру скасовано")

    assert "p***@example.test" in caplog.text
    assert "player.secret@example.test" not in caplog.text
    assert "smtp-password" not in caplog.text


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SMTP_PORT", "not-a-port"),
        ("SMTP_PORT", "70000"),
        ("SMTP_HOST", ""),
        ("SMTP_PASSWORD", ""),
    ],
)
@pytest.mark.requirement("FR-011")
def test_invalid_smtp_configuration_is_logged_without_connecting(monkeypatch, caplog, name, value):
    configure_smtp(monkeypatch)
    monkeypatch.setenv(name, value)

    def fail_if_connected(*args, **kwargs):
        raise AssertionError("Invalid SMTP settings must not connect")

    monkeypatch.setattr(mailer.smtplib, "SMTP", fail_if_connected)

    with caplog.at_level(logging.WARNING, logger="api.mailer"):
        mailer.send_cancellation_emails([notice()], "Гру скасовано")

    assert "ValueError" in caplog.text
    assert "smtp-password" not in caplog.text


@pytest.mark.requirement("FR-011")
def test_invalid_recipient_is_masked_in_failure_log(monkeypatch, caplog):
    configure_smtp(monkeypatch)

    class SMTPStub:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self):
            pass

        def login(self, username, password):
            pass

        def send_message(self, message):
            raise smtplib.SMTPException("invalid recipient")

    monkeypatch.setattr(mailer.smtplib, "SMTP", SMTPStub)

    with caplog.at_level(logging.WARNING, logger="api.mailer"):
        mailer.send_cancellation_emails([notice(recipients=("invalid-address",))], "Гру скасовано")

    assert "***" in caplog.text
    assert "invalid-address" not in caplog.text
