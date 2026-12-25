"""
pipeline.py - The single entry point the backend should call.

    sender:    create_key() -> share the key text on a SEPARATE channel
               send_secure_message(text, key_text) -> PNG bytes
    receiver:  open_secure_message(png_bytes, key_text) -> OpenResult

The image and the key never travel together. Errors are reported as fixed
codes with generic messages, so nothing sensitive leaks to the UI or logs.
"""

from dataclasses import dataclass
from typing import Optional

from integration.gan_adapter import (
    DEFAULT_COVER_DIR,
    EmbeddingFailedError,
    ExtractionError,
    NoCoverAvailableError,
    PayloadTooLargeError,
)
from security.decryption import AuthenticationError
from security.key_management import (
    InvalidKeyError,
    generate_key,
    key_fingerprint,
    key_from_string,
    key_to_string,
)
from steganography.decoder import receive_and_decrypt
from steganography.encoder_interface import max_message_bytes, send_message

ERROR_MESSAGES = {
    "invalid_key": "The key is not valid. Check that you copied it completely.",
    "invalid_image": "This image does not contain a valid LexSecure message.",
    "authentication_failed": "Authentication failed: wrong key or corrupted message.",
    "message_too_large": "The message is too large to hide in one image.",
    "no_cover": "No cover images are available. Contact the administrator.",
    "embedding_failed": "Could not create a verified image. Please try again.",
}


@dataclass(frozen=True)
class OpenResult:
    """Result of trying to open a received image. `message` is set only on success."""
    ok: bool
    message: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


def _fail(code: str) -> OpenResult:
    return OpenResult(ok=False, error_code=code, error_message=ERROR_MESSAGES[code])


def create_key():
    """Make a new key. Returns (key_text, fingerprint).

    Share key_text through a separate secure channel, never with the image.
    The fingerprint is safe to read aloud to confirm both sides have the same key.
    """
    key = generate_key()
    return key_to_string(key), key_fingerprint(key)


def send_secure_message(message: str, key_text: str, cover_dir=DEFAULT_COVER_DIR) -> bytes:
    """Encrypt and hide `message`. Returns PNG bytes.

    Raises InvalidKeyError, PayloadTooLargeError, NoCoverAvailableError or
    EmbeddingFailedError. Use the helpers in this module to turn them into
    user-facing text.
    """
    key = key_from_string(key_text)
    return send_message(message, key, cover_dir=cover_dir)


def open_secure_message(png_bytes: bytes, key_text: str) -> OpenResult:
    """Extract, authenticate and decrypt. Never raises for expected failures."""
    try:
        key = key_from_string(key_text)
    except InvalidKeyError:
        return _fail("invalid_key")

    try:
        return OpenResult(ok=True, message=receive_and_decrypt(png_bytes, key))
    except ExtractionError:
        return _fail("invalid_image")
    except AuthenticationError:
        return _fail("authentication_failed")


def describe_send_error(error: Exception) -> str:
    """Turn a send-side exception into a safe, user-facing message."""
    if isinstance(error, InvalidKeyError):
        return ERROR_MESSAGES["invalid_key"]
    if isinstance(error, PayloadTooLargeError):
        return ERROR_MESSAGES["message_too_large"]
    if isinstance(error, NoCoverAvailableError):
        return ERROR_MESSAGES["no_cover"]
    if isinstance(error, EmbeddingFailedError):
        return ERROR_MESSAGES["embedding_failed"]
    return "Something went wrong. Please try again."


def message_limit_bytes() -> int:
    """Maximum message size in UTF-8 bytes, for the UI's length check."""
    return max_message_bytes()