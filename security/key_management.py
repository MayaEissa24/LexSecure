"""
key_management.py - Secret key handling for LexSecure.

Rules this module follows:
  1. Keys come from the operating system's secure random generator.
  2. Keys live only in memory. This module never writes a key to disk or logs.
  3. Keys are never embedded in the image. They travel by a separate channel.
  4. Error messages never contain key material.
"""

import base64
import binascii
import getpass
import hashlib
import re

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_SIZE_BYTES = 32  # 32 bytes x 8 bits = 256 bits (AES-256)

# A 32-byte key becomes exactly 44 URL-safe Base64 characters:
# 43 characters of data followed by one "=" padding character.
_KEY_TEXT_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}=")

# A fixed label mixed into the fingerprint hash, so this fingerprint can't be
# confused with a plain SHA-256 of the key computed somewhere else.
_FINGERPRINT_LABEL = b"lexsecure-key-fingerprint-v1"


class InvalidKeyError(ValueError):
    """Raised when a key is missing, malformed, or the wrong size.

    Messages are deliberately generic: they never include the key itself.
    """


def generate_key() -> bytes:
    """Create a new random 256-bit key using the OS secure random generator."""
    return AESGCM.generate_key(bit_length=256)


def validate_key(key) -> bytes:
    """Check that `key` is exactly 32 bytes. Returns it as immutable bytes.

    Raises InvalidKeyError otherwise.
    """
    if not isinstance(key, (bytes, bytearray)):
        raise InvalidKeyError("Key must be bytes.")
    if len(key) != KEY_SIZE_BYTES:
        raise InvalidKeyError(
            f"Key must be exactly {KEY_SIZE_BYTES} bytes (256 bits)."
        )
    return bytes(key)


def key_to_string(key: bytes) -> str:
    """Encode a key as 44 characters of URL-safe Base64, for sharing as text."""
    key = validate_key(key)
    return base64.urlsafe_b64encode(key).decode("ascii")


def key_from_string(text: str) -> bytes:
    """Turn a shared key string back into 32 raw bytes.

    Whitespace and line breaks (common when copy-pasting) are ignored.
    Anything else that doesn't look like a valid key is rejected.
    """
    if not isinstance(text, str):
        raise InvalidKeyError("Key must be given as text.")

    cleaned = "".join(text.split())  # remove every space, tab and newline
    if not cleaned:
        raise InvalidKeyError("Key is empty.")

    if not _KEY_TEXT_PATTERN.fullmatch(cleaned):
        raise InvalidKeyError("Key format is invalid.")

    try:
        raw = base64.urlsafe_b64decode(cleaned.encode("ascii"))
    except (binascii.Error, ValueError):
        raise InvalidKeyError("Key format is invalid.") from None

    return validate_key(raw)


def key_fingerprint(key: bytes) -> str:
    """Return a short, non-secret ID for a key, like 'a1b2-c3d4'.

    Sender and receiver can compare fingerprints (by phone, for example) to
    confirm they hold the same key without ever revealing the key itself.
    This is a hash: it cannot be reversed to recover the key.
    """
    key = validate_key(key)
    digest = hashlib.sha256(_FINGERPRINT_LABEL + key).hexdigest()
    return f"{digest[:4]}-{digest[4:8]}"


def prompt_for_key(prompt: str = "Enter the secret key (input is hidden): ") -> bytes:
    """Ask the receiver to type or paste the key, without showing it on screen.

    Raises InvalidKeyError if what they enter is not a valid key.
    """
    text = getpass.getpass(prompt)
    return key_from_string(text)