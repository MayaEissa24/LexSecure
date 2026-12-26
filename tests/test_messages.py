from types import SimpleNamespace

import pytest
from sqlalchemy import func
from sqlalchemy.orm import Session

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import create_token

PNG = b"\x89PNG\r\n\x1a\n test image"


@pytest.fixture
def people(engine):
    """Sender 1, receiver 2 and a third user 3."""
    with Session(engine) as db:
        for name in ("sender", "receiver", "third"):
            user = User(email=f"{name}@example.com", full_name=name, password_hash="unused")
            db.add(user)
            db.flush()
        db.commit()
    return SimpleNamespace(
        **{
            name: {"Authorization": f"Bearer {create_token(user_id)}"}
            for user_id, name in enumerate(("sender", "receiver", "third"), start=1)
        }
    )


def send(engine, sender_id=1, receiver_id=2, save_file=True):
    """Store a sent message directly, without the GAN. test_flow.py uses the real routes."""
    with Session(engine) as db:
        message = Communication(
            sender_id=sender_id, receiver_id=receiver_id, sent_at=func.now()
        )
        db.add(message)
        db.flush()
        name = f"image-{message.id}.png"
        db.add(
            ImageRecord(
                owner_id=sender_id,
                communication_id=message.id,
                storage_name=name,
                sha256="0" * 64,
                width=256,
                height=256,
                size_bytes=len(PNG),
            )
        )
        db.commit()
        if save_file:
            (get_settings().storage_dir / name).write_bytes(PNG)
        return message.id


def test_inbox_shows_only_my_messages(client, engine, people):
    first = send(engine)
    second = send(engine)
    other = send(engine, sender_id=2, receiver_id=3)

    items = client.get("/api/messages/inbox", headers=people.receiver).json()
    assert [item["id"] for item in items] == [second, first]
    assert items[0]["sender_name"] == "sender"
    assert items[0]["opened_at"] is None

    third = client.get("/api/messages/inbox", headers=people.third).json()
    assert [item["id"] for item in third] == [other]
    assert client.get("/api/messages/inbox", headers=people.sender).json() == []


def test_inbox_needs_login(client):
    assert client.get("/api/messages/inbox").status_code == 401


def test_receiver_can_download_using_the_inbox_link(client, engine, people):
    send(engine)
    link = client.get("/api/messages/inbox", headers=people.receiver).json()[0]["image_url"]
    answer = client.get(link, headers=people.receiver)
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "image/png"
    assert answer.headers["cache-control"] == "no-store"
    assert answer.content == PNG


def test_third_user_gets_404(client, engine, people):
    message_id = send(engine)
    missing = client.get("/api/messages/999/image", headers=people.third)
    assert missing.status_code == 404
    answer = client.get(f"/api/messages/{message_id}/image", headers=people.third)
    assert answer.status_code == 404
    # Same answer as a message that does not exist, so nothing is revealed.
    assert answer.json() == missing.json()


def test_download_needs_login(client, engine, people):
    assert client.get(f"/api/messages/{send(engine)}/image").status_code == 401


def test_missing_file_gives_404(client, engine, people):
    message_id = send(engine, save_file=False)
    answer = client.get(f"/api/messages/{message_id}/image", headers=people.receiver)
    assert answer.status_code == 404
