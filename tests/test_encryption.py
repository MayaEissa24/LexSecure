"""Tests for security/encryption.py and security/decryption.py"""

import dataclasses

import pytest

from security.decryption import (
    AuthenticationError,
    decrypt_message,
    decrypt_message_to_text,
)
from security.encryption import (
    NONCE_SIZE_BYTES,
    TAG_SIZE_BYTES,
    EncryptedMessage,
    EncryptionError,
    encrypt_message,
)
from security.key_management import InvalidKeyError, generate_key


@pytest.fixture
def key():
    return generate_key()


# ---------- normal use ----------

def test_encrypt_decrypt_round_trip(key):
    message = "Settlement offer: 250,000 USD, expires Friday."
    encrypted = encrypt_message(message, key)
    assert decrypt_message_to_text(encrypted, key) == message


def test_unicode_and_arabic_message(key):
    message = "سري للغاية: موعد الجلسة الثلاثاء ٩ صباحاً ✓"
    encrypted = encrypt_message(message, key)
    assert decrypt_message_to_text(encrypted, key) == message


def test_empty_message(key):
    encrypted = encrypt_message("", key)
    assert encrypted.ciphertext == b""
    assert len(encrypted.tag) == TAG_SIZE_BYTES
    assert decrypt_message(encrypted, key) == b""


def test_long_message(key):
    message = "Confidential clause. " * 50_000  # about 1 MB
    encrypted = encrypt_message(message, key)
    assert decrypt_message_to_text(encrypted, key) == message


def test_bytes_input(key):
    data = bytes(range(256))
    assert decrypt_message(encrypt_message(data, key), key) == data


# ---------- structure ----------

def test_output_sizes(key):
    encrypted = encrypt_message("hello", key)
    assert len(encrypted.nonce) == NONCE_SIZE_BYTES == 12
    assert len(encrypted.tag) == TAG_SIZE_BYTES == 16
    assert len(encrypted.ciphertext) == len("hello".encode())


def test_ciphertext_hides_plaintext(key):
    encrypted = encrypt_message("hello world", key)
    assert b"hello world" not in encrypted.ciphertext


def test_nonces_are_unique_across_many_encryptions(key):
    nonces = {encrypt_message("same message", key).nonce for _ in range(1000)}
    assert len(nonces) == 1000


def test_same_message_gives_different_ciphertext(key):
    a = encrypt_message("same message", key)
    b = encrypt_message("same message", key)
    assert a.ciphertext != b.ciphertext


# ---------- wrong key ----------

def test_wrong_key_fails(key):
    encrypted = encrypt_message("secret", key)
    with pytest.raises(AuthenticationError):
        decrypt_message(encrypted, generate_key())


def test_authentication_error_message_is_generic(key):
    encrypted = encrypt_message("secret", key)
    with pytest.raises(AuthenticationError) as excinfo:
        decrypt_message(encrypted, generate_key())
    text = str(excinfo.value)
    assert "secret" not in text
    assert key.hex() not in text


# ---------- tampering ----------

def test_modified_ciphertext_fails(key):
    encrypted = encrypt_message("transfer 1000 USD", key)
    flipped = bytes([encrypted.ciphertext[0] ^ 1]) + encrypted.ciphertext[1:]
    tampered = dataclasses.replace(encrypted, ciphertext=flipped)
    with pytest.raises(AuthenticationError):
        decrypt_message(tampered, key)


def test_modified_tag_fails(key):
    encrypted = encrypt_message("transfer 1000 USD", key)
    flipped = bytes([encrypted.tag[0] ^ 1]) + encrypted.tag[1:]
    tampered = dataclasses.replace(encrypted, tag=flipped)
    with pytest.raises(AuthenticationError):
        decrypt_message(tampered, key)


def test_modified_nonce_fails(key):
    encrypted = encrypt_message("transfer 1000 USD", key)
    flipped = bytes([encrypted.nonce[0] ^ 1]) + encrypted.nonce[1:]
    tampered = dataclasses.replace(encrypted, nonce=flipped)
    with pytest.raises(AuthenticationError):
        decrypt_message(tampered, key)


def test_truncated_ciphertext_fails(key):
    encrypted = encrypt_message("transfer 1000 USD", key)
    tampered = dataclasses.replace(encrypted, ciphertext=encrypted.ciphertext[:-1])
    with pytest.raises(AuthenticationError):
        decrypt_message(tampered, key)


def test_wrong_size_nonce_or_tag_fails(key):
    encrypted = encrypt_message("hello", key)
    with pytest.raises(AuthenticationError):
        decrypt_message(dataclasses.replace(encrypted, nonce=b"short"), key)
    with pytest.raises(AuthenticationError):
        decrypt_message(dataclasses.replace(encrypted, tag=b"short"), key)


# ---------- bad inputs ----------

def test_invalid_key_rejected_on_encrypt():
    with pytest.raises(InvalidKeyError):
        encrypt_message("hello", b"too short")


def test_invalid_key_rejected_on_decrypt(key):
    encrypted = encrypt_message("hello", key)
    with pytest.raises(InvalidKeyError):
        decrypt_message(encrypted, b"too short")


def test_non_text_message_rejected(key):
    with pytest.raises(EncryptionError):
        encrypt_message(12345, key)


def test_encrypted_message_is_immutable(key):
    encrypted = encrypt_message("hello", key)
    with pytest.raises(dataclasses.FrozenInstanceError):
        encrypted.nonce = b"x" * 12