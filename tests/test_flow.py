"""The whole flow through the API: real GAN, real encryption, invented messages."""

import io
import json
import logging
import tempfile
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from sqlalchemy import text

from ai_models.gan import inference
from database.connection import get_settings
from integration.gan_adapter import extract_payload
from schemas.messages import EmbedRequest, EmbedResponse, ExtractRequest, ExtractResponse
from security.key_management import key_from_string
from services import encryption_service, gan_service

ENGLISH = "Invented message: the hearing moved to Monday.\nPlease bring the blue folder."
ARABIC = "رسالة تجريبية: تم نقل الجلسة إلى يوم الاثنين. أحضر الملف الأزرق."
REAL_PHOTOS = gan_service.COVER_DIR
needs_real_photos = pytest.mark.skipif(
    not (REAL_PHOTOS / "approved.json").exists(),
    reason="approved cover images are not available on this machine",
)


def picture(kind="smooth", size=(256, 256), file_format="PNG") -> bytes:
    y, x = np.mgrid[0 : size[1], 0 : size[0]]
    if kind == "smooth":
        pixels = np.stack([x % 256, y % 256, (x + y) // 4 % 256], axis=2)
    else:  # stripes: the GAN cannot hide a message in this picture
        pixels = np.repeat((x // 4 % 2 * 255)[..., None], 3, axis=2)
    output = io.BytesIO()
    Image.fromarray(pixels.astype(np.uint8)).save(output, format=file_format)
    return output.getvalue()


@pytest.fixture
def photos(tmp_path_factory, monkeypatch):
    """Use invented photos. Call it with file names and contents to replace them."""
    folder = tmp_path_factory.mktemp("covers")
    monkeypatch.setattr(gan_service, "COVER_DIR", folder)

    def use(**files):
        for name, content in files.items():
            (folder / f"{name}.png").write_bytes(content)
        names = [f"{name}.png" for name in files]
        (folder / "approved.json").write_text(json.dumps({"approved": names}))

    use(one=picture(), two=picture())
    return use


@pytest.fixture
def tried(monkeypatch):
    """Record which photo files are tried, in order."""
    names = []
    original = gan_service._hide_in

    def record(photo, message, key):
        names.append(photo.name)
        return original(photo, message, key)

    monkeypatch.setattr(gan_service, "_hide_in", record)
    return names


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


def send(client, headers, **changes):
    data = {"receiver_email": "b@example.com", "message": ENGLISH} | changes
    return client.post("/api/steganography/embed", json=data, headers=headers)


def read(client, headers, message_id, key):
    return client.post(
        "/api/steganography/extract", json={"message_id": message_id, "key": key}, headers=headers
    )


def saved_files():
    return list(get_settings().storage_dir.iterdir())


def inbox(client, headers):
    return client.get("/api/messages/inbox", headers=headers).json()


def used_photos(engine):
    with engine.connect() as db:
        return list(db.scalars(text("SELECT cover_name FROM image_records ORDER BY id")))


@pytest.mark.parametrize("message", [ENGLISH, ARABIC, "س" * 3293 + "x"])
def test_right_key_opens_the_exact_message(client, users, photos, message):
    sent = send(client, users.a, message=message)
    assert sent.status_code == 201
    assert len(sent.json()["key"]) == 44
    assert sent.headers["cache-control"] == "no-store"
    answer = read(client, users.b, sent.json()["message_id"], sent.json()["key"])
    assert answer.status_code == 200
    assert answer.json()["message"] == message
    assert answer.headers["cache-control"] == "no-store"


def test_a_sends_b_reads_wrong_key_fails_c_is_refused(client, users, photos):
    sent = send(client, users.a).json()
    message_id, key = sent["message_id"], sent["key"]

    item = inbox(client, users.b)[0]
    assert item["sender_email"] == "a@example.com"
    image = client.get(item["image_url"], headers=users.b)
    with Image.open(io.BytesIO(image.content)) as stored:
        assert (stored.format, stored.size) == ("PNG", (256, 256))

    wrong = read(client, users.b, message_id, encryption_service.create_key()[0])
    assert wrong.status_code == 400
    assert wrong.json()["detail"] == "Authentication failed: wrong key or corrupted message."
    unfinished = read(client, users.b, message_id, key[:20])
    assert unfinished.status_code == 400
    assert "copied it completely" in unfinished.json()["detail"]
    assert inbox(client, users.b)[0]["opened_at"] is None

    # The third user and the sender are refused even with the right key.
    missing = read(client, users.c, 999, key)
    for person in (users.c, users.a):
        answer = read(client, person, message_id, key)
        assert answer.status_code == 404
        assert answer.json() == missing.json()
    assert inbox(client, users.c) == []

    assert read(client, users.b, message_id, key).json()["message"] == ENGLISH
    assert inbox(client, users.b)[0]["opened_at"] is not None


def test_every_message_gets_a_new_key(client, users, photos):
    first, second = send(client, users.a).json(), send(client, users.a).json()
    assert first["key"] != second["key"]
    assert first["key_fingerprint"] != second["key_fingerprint"]
    assert read(client, users.b, second["message_id"], first["key"]).status_code == 400


@needs_real_photos
def test_real_approved_photo_is_used_and_remembered(client, engine, users, tried):
    sent = send(client, users.a, message=ARABIC).json()
    approved = json.loads((REAL_PHOTOS / "approved.json").read_text())["approved"]
    assert used_photos(engine) == [tried[-1]]
    assert tried[-1] in approved

    # The saved photo name is the one really used: the images look almost the same.
    with Image.open(REAL_PHOTOS / tried[-1]) as photo:
        original = np.asarray(inference.prepare_cover(photo), dtype=float)
    with Image.open(saved_files()[0]) as stored:
        assert np.abs(np.asarray(stored, dtype=float) - original).mean() < 10
    assert read(client, users.b, sent["message_id"], sent["key"]).json()["message"] == ARABIC


def test_photos_are_chosen_at_random(photos, monkeypatch):
    photos(**{f"p{number}": b"unused" for number in range(20)})
    monkeypatch.setattr(gan_service, "_hide_in", lambda photo, *_: photo.name.encode())
    chosen = {gan_service.hide_message("hi", "unused").cover_name for _ in range(60)}
    assert len(chosen) > 5


def test_bad_photos_are_skipped(client, engine, users, photos, tried, monkeypatch):
    photos(striped=picture("stripes"), damaged=b"not an image", good=picture())
    order = ["striped.png", "damaged.png", "good.png"]
    monkeypatch.setattr(  # try the bad photos first
        gan_service.secrets.SystemRandom,
        "sample",
        lambda _, found, count: sorted(found, key=lambda photo: order.index(photo.name))[:count],
    )
    assert send(client, users.a).status_code == 201
    assert tried == order
    assert used_photos(engine) == ["good.png"]


def test_five_failed_tries_give_a_clear_error(client, engine, users, photos, tried):
    photos(**{f"bad{number}": picture("stripes") for number in range(7)})
    answer = send(client, users.a)
    assert answer.status_code == 503
    assert answer.json()["detail"] == "The message could not be hidden safely. Please try again."
    assert len(tried) == len(set(tried)) == 5
    assert saved_files() == [] and used_photos(engine) == []
    assert inbox(client, users.b) == []


def test_no_photos_gives_a_clear_error(client, users, photos):
    photos()
    answer = send(client, users.a)
    assert answer.status_code == 503
    assert "No cover photos are available" in answer.json()["detail"]


def test_single_use_photos(client, engine, users, photos, monkeypatch):
    monkeypatch.setattr(get_settings(), "covers_single_use", True)
    photos(one=picture(), two=picture(), three=picture())
    # Three people send at the same moment and all want the same photo first.
    # Each must still get a different one.
    monkeypatch.setattr(
        gan_service.secrets.SystemRandom, "sample", lambda _, found, count: found[:count]
    )
    with ThreadPoolExecutor(3) as pool:
        answers = list(pool.map(lambda _: send(client, users.a), range(3)))
    assert [answer.status_code for answer in answers] == [201] * 3
    assert sorted(used_photos(engine)) == ["one.png", "three.png", "two.png"]

    refused = send(client, users.a)
    assert refused.status_code == 503
    assert "All cover photos have been used" in refused.json()["detail"]
    assert len(saved_files()) == 3

    monkeypatch.setattr(get_settings(), "covers_single_use", False)
    assert send(client, users.a).status_code == 201


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"receiver_email": "nobody@example.com"}, 404),
        ({"message": "   "}, 422),
        ({"message": "x" * 6588}, 422),
        ({"message": "س" * 3294}, 422),
    ],
)
def test_bad_send_is_refused_and_saves_nothing(client, users, photos, changes, code):
    assert send(client, users.a, **changes).status_code == code
    assert saved_files() == []


def test_damaged_image_gives_a_clear_error(client, users, photos):
    sent = send(client, users.a).json()
    saved_files()[0].write_bytes(picture())
    answer = read(client, users.b, sent["message_id"], sent["key"])
    assert answer.status_code == 422
    assert "does not contain a valid" in answer.json()["detail"]


@pytest.mark.parametrize("path", ["/api/detection/predict", "/api/explain/shap"])
def test_detection_and_shap(client, users, path):
    def post(data):
        return client.post(path, files={"image": ("image.png", data)}, headers=users.a)

    good = post(picture())
    assert good.status_code == 200
    assert good.json()["is_mock"] is True
    assert post(picture(file_format="JPEG")).status_code == 415
    assert post(picture(size=(300, 256))).status_code == 422
    assert post(b"this is not an image").status_code == 415
    assert post(b"x" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_every_route_needs_login(client):
    image = {"image": ("image.png", picture())}
    answers = [
        send(client, {}),
        read(client, {}, 1, "key"),
        client.post("/api/detection/predict", files=image),
        client.post("/api/explain/shap", files=image),
    ]
    assert [answer.status_code for answer in answers] == [401] * 4


def readable_forms(message, key):
    """The message, its words and the key, in every form that would be a leak."""
    words = [word for word in message.split() if len(word) > 4]
    forms = [part.encode(code) for part in [message, *words] for code in ("utf-8", "utf-16-le")]
    return [*forms, key.encode(), key_from_string(key)]


@pytest.mark.parametrize("message", [ENGLISH, ARABIC])
def test_message_and_key_cannot_be_read_anywhere(
    client, engine, users, photos, message, caplog, capfd, monkeypatch, tmp_path_factory
):
    temporary = tmp_path_factory.mktemp("temporary")
    monkeypatch.setattr(tempfile, "tempdir", str(temporary))
    caplog.set_level(logging.DEBUG)

    sent = send(client, users.a, message=message).json()
    key = sent["key"]
    wrong_key = encryption_service.create_key()[0]
    assert read(client, users.b, sent["message_id"], wrong_key).status_code == 400
    assert read(client, users.b, sent["message_id"], key).json()["message"] == message
    too_long_key = read(client, users.b, sent["message_id"], key * 10)
    assert too_long_key.status_code == 422 and key not in too_long_key.text
    too_long_message = send(client, users.a, message=message * 400)
    assert too_long_message.status_code == 422 and message[:20] not in too_long_message.text

    # 1. Hidden data: the raw bits and the repaired data, exactly as an attacker gets them.
    png = saved_files()[0].read_bytes()
    with Image.open(io.BytesIO(png)) as image:
        raw = np.packbits(inference.extract_bits(image.convert("RGB"))).tobytes()
    payload = extract_payload(png)
    assert len(payload) == len(message.encode()) + 37  # so this really is the hidden message
    # 2. The database: every value in every table, plus 3. the logs and printed text.
    with engine.connect() as db:
        tables = db.scalars(
            text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        ).all()
        database = "".join(
            str(row) for name in tables for row in db.execute(text(f'SELECT t::text FROM "{name}" t'))
        )
    assert "a@example.com" in database  # so the check really sees the stored values
    printed = capfd.readouterr()
    logs = caplog.text + printed.out + printed.err
    assert "/api/steganography/embed" in logs  # so the check really sees the logs

    places = [raw, payload, png, database.encode(), logs.encode()]
    for form in [*readable_forms(message, key), wrong_key.encode()]:
        assert not any(form in place for place in places)
    # 4. No temporary files are left, and only the PNG is stored.
    assert list(temporary.iterdir()) == []
    assert [file.suffix for file in saved_files()] == [".png"]


def test_same_message_looks_different_every_time(client, users, photos):
    send(client, users.a)
    send(client, users.a)
    first, second = (extract_payload(file.read_bytes()) for file in saved_files())
    assert first != second


def test_messages_and_keys_are_not_shown_when_printed():
    objects = [
        EmbedRequest(receiver_email="b@example.com", message="SECRET"),
        EmbedResponse(message_id=1, receiver_email="b@example.com", key="SECRET", key_fingerprint="a"),
        ExtractRequest(message_id=1, key="SECRET"),
        ExtractResponse(message_id=1, message="SECRET"),
    ]
    assert "SECRET" not in repr(objects) + str(objects)
