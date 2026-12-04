import smtplib
from datetime import datetime

import mailer
import pytest
from db import SessionLocal
from models import Enrollment

BLOCK_OVER_GAME_1 = {"starts_at": "2026-10-10T19:00:00Z", "ends_at": "2026-10-10T22:00:00Z"}


def enroll_owner_on_game_1():
    session = SessionLocal()
    try:
        session.add(
            Enrollment(
                game_id="game_1",
                player_id="user_3",
                enrolled_at=datetime(2026, 10, 1, 10, 0),
            )
        )
        session.commit()
    finally:
        session.close()


def configure_smtp(monkeypatch, fail=False):
    monkeypatch.setenv("SMTP_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    monkeypatch.setenv("SMTP_FROM", "games@example.test")
    sent_messages = []

    class SMTPStub:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self):
            pass

        def send_message(self, message):
            if fail:
                raise smtplib.SMTPException("mail service unavailable")
            sent_messages.append(message)

    monkeypatch.setattr(mailer.smtplib, "SMTP", SMTPStub)
    return sent_messages


@pytest.mark.requirement("FR-011")
def test_delete_game_sends_one_email_to_each_enrolled_player(client, monkeypatch, master_headers):
    enroll_owner_on_game_1()
    sent_messages = configure_smtp(monkeypatch)

    response = client.delete("/api/v1/games/game_1", headers=master_headers)

    assert response.status_code == 204
    assert sorted(message["To"] for message in sent_messages) == ["owner@club.test", "player@club.test"]


@pytest.mark.requirement("FR-011")
def test_delete_game_succeeds_when_smtp_fails(client, monkeypatch, master_headers):
    configure_smtp(monkeypatch, fail=True)

    response = client.delete("/api/v1/games/game_1", headers=master_headers)

    assert response.status_code == 204
    assert client.get("/api/v1/games/game_1").status_code == 404


@pytest.mark.requirement("FR-011")
def test_room_period_block_sends_one_email_to_each_enrolled_player(client, monkeypatch, owner_headers):
    enroll_owner_on_game_1()
    sent_messages = configure_smtp(monkeypatch)

    response = client.post(
        "/api/v1/rooms/room_1/blocks",
        json=BLOCK_OVER_GAME_1,
        headers=owner_headers,
    )

    assert response.status_code == 201
    assert sorted(message["To"] for message in sent_messages) == ["owner@club.test", "player@club.test"]
