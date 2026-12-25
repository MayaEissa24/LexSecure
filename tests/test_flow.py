"""The whole flow through the API: real GAN, mock encryption, invented messages."""

import io
import logging
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from database.connection import get_settings

MESSAGE = "Invented message: the meeting is on Monday. رسالة تجريبية"
KEY = "invented-key-1"


def picture(kind="photo", size=(256, 256), file_format="PNG") -> bytes:
    y, x = np.mgrid[0 : size[1], 0 : size[0]]
    pixels = np.stack([x % 256, y % 256, (x + y) // 4 % 256], axis=2)
    if kind == "stripes":
        pixels = np.repeat((x // 4 % 2 * 255)[..., None], 3, axis=2)
    output = io.BytesIO()
    Image.fromarray(pixels.astype(np.uint8)).save(output, format=file_format)
    return output.getvalue()


@pytest.fixture
def users(client):
    """Register and log in user A (sender), user B (receiver) and user C (third user)."""
    result = {}
    for name in "abc":
        email, password = f"{name}@example.com", "invented-password"
        client.post(
            "/api/auth/register",
            json={"email": email, "full_name": f"User {name}", "password": password},
        )
        token = client.post("/api/auth/login", data={"username": email, "password": password})
        result[name] = {"Authorization": f"Bearer {token.json()['access_token']}"}
    return SimpleNamespace(**result)


def send(client, headers, image=None, **changes):
    form = {"receiver_email": "b@example.com", "message": MESSAGE, "key": KEY} | changes
    files = {"image": ("cover", image or picture())}
    return client.post("/api/steganography/embed", data=form, files=files, headers=headers)


def read(client, headers, message_id, key=KEY):
    return client.post(
        "/api/steganography/extract", json={"message_id": message_id, "key": key}, headers=headers
    )


def saved_files():
    return list(get_settings().storage_dir.iterdir())


def inbox(client, headers):
    return client.get("/api/messages/inbox", headers=headers).json()


def test_a_sends_b_reads_wrong_key_fails_c_is_refused(client, users):
    sent = send(client, users.a)
    assert sent.status_code == 201
    message_id = sent.json()["message_id"]
    assert sent.json()["is_mock"] is True

    item = inbox(client, users.b)[0]
    assert item["sender_email"] == "a@example.com"
    image = client.get(item["image_url"], headers=users.b)
    with Image.open(io.BytesIO(image.content)) as stored:
        assert (stored.format, stored.size) == ("PNG", (256, 256))

    wrong = read(client, users.b, message_id, key="wrong-key-123")
    assert (wrong.status_code, wrong.json()["detail"]) == (400, "The key is wrong.")
    assert inbox(client, users.b)[0]["opened_at"] is None

    # The third user and the sender are refused even with the right key.
    missing = read(client, users.c, 999)
    for person in (users.c, users.a):
        answer = read(client, person, message_id)
        assert answer.status_code == 404
        assert answer.json() == missing.json()
    assert inbox(client, users.c) == []

    right = read(client, users.b, message_id)
    assert right.status_code == 200
    assert right.json()["message"] == MESSAGE
    assert right.headers["cache-control"] == "no-store"
    assert inbox(client, users.b)[0]["opened_at"] is not None


def test_jpeg_cover_is_saved_as_png(client, users):
    assert send(client, users.a, picture(size=(640, 480), file_format="JPEG")).status_code == 201
    assert saved_files()[0].read_bytes().startswith(b"\x89PNG")


def test_unsafe_image_asks_for_another_and_saves_nothing(client, users):
    answer = send(client, users.a, picture("stripes"))
    assert answer.status_code == 422
    assert "choose another image" in answer.json()["detail"]
    assert saved_files() == []
    assert inbox(client, users.b) == []


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"receiver_email": "nobody@example.com"}, 404),
        ({"message": "   "}, 422),
        ({"message": "x" * 5000}, 422),
        ({"key": "short"}, 422),
        ({"image": b"this is not an image"}, 415),
        ({"image": picture(file_format="GIF")}, 415),
        ({"image": b"x" * (5 * 1024 * 1024 + 1)}, 413),
    ],
)
def test_bad_send_is_refused_and_saves_nothing(client, users, changes, code):
    assert send(client, users.a, **changes).status_code == code
    assert saved_files() == []


def test_damaged_image_gives_a_clear_error(client, users):
    message_id = send(client, users.a).json()["message_id"]
    saved_files()[0].write_bytes(picture())
    answer = read(client, users.b, message_id)
    assert answer.status_code == 422
    assert "damaged" in answer.json()["detail"]


def test_summary_is_labelled_as_mock(client, users):
    answer = client.post("/api/messages/summarize", json={"text": MESSAGE}, headers=users.a)
    assert answer.status_code == 200
    assert answer.json()["is_mock"] is True
    assert answer.json()["summary"].startswith("[Demo result]")


@pytest.mark.parametrize("path", ["/api/detection/predict", "/api/explain/shap"])
def test_detection_and_shap(client, users, path):
    def post(data):
        return client.post(path, files={"image": ("image.png", data)}, headers=users.a)

    good = post(picture())
    assert good.status_code == 200
    assert good.json()["is_mock"] is True
    assert post(picture(file_format="JPEG")).status_code == 415
    assert post(picture(size=(300, 256))).status_code == 422


def test_every_route_needs_login(client):
    image = {"image": ("image.png", picture())}
    answers = [
        client.post("/api/messages/summarize", json={"text": "hi"}),
        send(client, {}),
        read(client, {}, 1),
        client.post("/api/detection/predict", files=image),
        client.post("/api/explain/shap", files=image),
    ]
    assert [answer.status_code for answer in answers] == [401] * 5


def test_message_and_key_are_not_logged_or_repeated(client, users, caplog):
    caplog.set_level(logging.DEBUG)
    message_id = send(client, users.a).json()["message_id"]
    read(client, users.b, message_id)
    too_long_key = "invented-long-key" * 20
    refused = read(client, users.b, message_id, key=too_long_key)
    assert refused.status_code == 422
    assert "invented-long-key" not in refused.text
    assert MESSAGE not in caplog.text
    assert KEY not in caplog.text
