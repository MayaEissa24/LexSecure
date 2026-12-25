"""
decryption.py - AES-256-GCM authenticated decryption for LexSecure.

Plaintext is returned ONLY if authentication succeeds. Every failure
(wrong key, modified data) produces the same generic error, so an
attacker learns nothing about why it failed.
"""

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from security.encryption import (
    ASSOCIATED_DATA,
    NONCE_SIZE_BYTES,
    TAG_SIZE_BYTES,
    EncryptedMessage,
)
from security.key_management import validate_key


class AuthenticationError(Exception):
    """Raised when decryption fails: wrong key or modified/corrupted data."""

    def __init__(self):
        super().__init__("Authentication failed: wrong key or corrupted message.")


def decrypt_message(encrypted: EncryptedMessage, key: bytes) -> bytes:
    """Decrypt and authenticate. Returns the plaintext bytes.

    Raises AuthenticationError on a wrong key or any modification.
    """
    key = validate_key(key)

    if (
        len(encrypted.nonce) != NONCE_SIZE_BYTES
        or len(encrypted.tag) != TAG_SIZE_BYTES
    ):
        raise AuthenticationError()

    combined = encrypted.ciphertext + encrypted.tag
    try:
        return AESGCM(key).decrypt(encrypted.nonce, combined, ASSOCIATED_DATA)
    except InvalidTag:
        raise AuthenticationError() from None


def decrypt_message_to_text(encrypted: EncryptedMessage, key: bytes) -> str:
    """Same as decrypt_message, but returns a UTF-8 string."""
    plaintext = decrypt_message(encrypted, key)
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError:
        raise AuthenticationError() from None