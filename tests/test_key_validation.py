"""Tests for security/key_management.py"""

import base64

import pytest

from security.key_management import (
    KEY_SIZE_BYTES,
    InvalidKeyError,
    generate_key,
    key_fingerprint,
    key_from_string,
    key_to_string,
    prompt_for_key,
    validate_key,
)


# ---------- generation ----------

def test_generate_key_is_32_bytes():
    key = generate_key()
    assert isinstance(key, bytes)
    assert len(key) == KEY_SIZE_BYTES == 32


def test_generated_keys_are_unique():
    assert generate_key() != generate_key()


# ---------- text encoding ----------

def test_key_string_round_trip():
    key = generate_key()
    assert key_from_string(key_to_string(key)) == key


def test_key_string_is_44_characters():
    assert len(key_to_string(generate_key())) == 44


def test_key_from_string_ignores_whitespace():
    key = generate_key()
    text = key_to_string(key)
    messy = text[:10] + " \n\t " + text[10:] + "  \n"
    assert key_from_string(messy) == key


# ---------- validation ----------

@pytest.mark.parametrize("bad_key", [b"", b"short", bytes(16), bytes(33)])
def test_validate_key_rejects_wrong_length(bad_key):
    with pytest.raises(InvalidKeyError):
        validate_key(bad_key)


@pytest.mark.parametrize("bad_key", ["text", 123, None])
def test_validate_key_rejects_non_bytes(bad_key):
    with pytest.raises(InvalidKeyError):
        validate_key(bad_key)


def test_validate_key_accepts_bytearray():
    key = generate_key()
    assert validate_key(bytearray(key)) == key


@pytest.mark.parametrize(
    "bad_text",
    [
        "",
        "   ",
        "not-a-valid-key",
        "!" * 44,
        "A" * 43,  # right-ish length but missing the "=" padding
        "A" * 44,  # 44 characters but no "=" padding
    ],
)
def test_key_from_string_rejects_bad_input(bad_text):
    with pytest.raises(InvalidKeyError):
        key_from_string(bad_text)


@pytest.mark.parametrize("not_text", [b"bytes", None])
def test_key_from_string_rejects_non_text(not_text):
    with pytest.raises(InvalidKeyError):
        key_from_string(not_text)


def test_error_messages_do_not_leak_key_material():
    key = generate_key()

    bad_bytes = key[:-1]
    with pytest.raises(InvalidKeyError) as excinfo:
        validate_key(bad_bytes)
    message = str(excinfo.value)
    assert repr(bad_bytes) not in message
    assert bad_bytes.hex() not in message
    assert base64.urlsafe_b64encode(bad_bytes).decode() not in message

    bad_text = key_to_string(key)[:-2]
    with pytest.raises(InvalidKeyError) as excinfo:
        key_from_string(bad_text)
    assert bad_text not in str(excinfo.value)


# ---------- fingerprint ----------

def test_fingerprint_is_stable_and_formatted():
    key = generate_key()
    fp = key_fingerprint(key)
    assert fp == key_fingerprint(key)
    assert len(fp) == 9 and fp[4] == "-"
    assert all(c in "0123456789abcdef-" for c in fp)


def test_fingerprint_differs_between_keys():
    assert key_fingerprint(bytes(32)) != key_fingerprint(bytes([1]) * 32)


# ---------- receiver prompt ----------

def test_prompt_for_key_returns_key_from_hidden_input(monkeypatch):
    key = generate_key()
    monkeypatch.setattr(
        "security.key_management.getpass.getpass",
        lambda *args, **kwargs: key_to_string(key),
    )
    assert prompt_for_key() == key


def test_prompt_for_key_rejects_invalid_input(monkeypatch):
    monkeypatch.setattr(
        "security.key_management.getpass.getpass",
        lambda *args, **kwargs: "this is not a key",
    )
    with pytest.raises(InvalidKeyError):
        prompt_for_key()