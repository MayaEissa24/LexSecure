from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import text

from database.connection import get_settings
from routes.auth import create_token

USER = {"email": "Sara@example.com", "full_name": "Sara", "password": "correct-horse"}


def login(client, email="sara@example.com", password=USER["password"]):
    return client.post("/api/auth/login", data={"username": email, "password": password})


def me(client, token):
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_uses_only_the_test_database(engine):
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "lexsecure_test"


def test_register_login_me(client):
    created = client.post("/api/auth/register", json=USER)
    assert created.status_code == 201
    expected = {"id": 1, "email": "sara@example.com", "full_name": "Sara"}
    assert created.json() == expected

    answer = login(client, email="SARA@example.com")
    assert answer.status_code == 200
    assert me(client, answer.json()["access_token"]).json() == expected


def test_password_is_stored_as_bcrypt_hash(client, engine):
    client.post("/api/auth/register", json=USER)
    with engine.connect() as connection:
        stored = connection.scalar(text("SELECT password_hash FROM users"))
    assert stored.startswith("$2b$")
    assert USER["password"] not in stored


def test_same_email_twice_is_refused(client):
    client.post("/api/auth/register", json=USER)
    again = client.post("/api/auth/register", json=USER | {"email": "sara@EXAMPLE.com"})
    assert again.status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"email": "not-an-email"},
        {"password": "short"},
        {"password": "x" * 73},
        {"password": "م" * 37},  # 74 bytes
        {"full_name": "   "},
    ],
)
def test_bad_registration_is_refused(client, change):
    assert client.post("/api/auth/register", json=USER | change).status_code == 422


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/auth/register", json=USER)
    wrong = login(client, password="wrong-password")
    unknown = login(client, email="nobody@example.com")
    too_long = login(client, password="x" * 100)
    assert wrong.status_code == unknown.status_code == too_long.status_code == 401
    assert wrong.json() == unknown.json() == too_long.json()


def test_login_token_expires_in_one_hour(client):
    client.post("/api/auth/register", json=USER)
    claims = jwt.get_unverified_claims(login(client).json()["access_token"])
    left = claims["exp"] - datetime.now(timezone.utc).timestamp()
    assert 3500 < left <= 3600


def test_bad_tokens_are_refused(client):
    client.post("/api/auth/register", json=USER)
    secret = get_settings().jwt_secret
    later = datetime.now(timezone.utc) + timedelta(hours=1)
    assert me(client, create_token(1)).status_code == 200

    bad = {
        "expired": create_token(1, timedelta(seconds=-1)),
        "wrong secret": jwt.encode({"sub": "1", "exp": later}, "x" * 64, "HS256"),
        "no expiry": jwt.encode({"sub": "1"}, secret, "HS256"),
        "no user id": jwt.encode({"exp": later}, secret, "HS256"),
        "unknown user": create_token(999),
        "not a token": "abc",
    }
    assert {name: me(client, token).status_code for name, token in bad.items()} == dict.fromkeys(
        bad, 401
    )
    assert client.get("/api/auth/me").status_code == 401
