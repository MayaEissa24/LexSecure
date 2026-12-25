"""
encoder_interface.py - Sender side: message text + key -> stego PNG bytes.
"""

from integration.gan_adapter import DEFAULT_COVER_DIR, PayloadTooLargeError, embed_payload
from security.encryption import encrypt_message
from security.error_correction import max_payload_bytes
from security.payload import PAYLOAD_OVERHEAD_BYTES, serialize_payload


def max_message_bytes() -> int:
    """Largest message in UTF-8 BYTES (not characters) that fits in one image."""
    return max_payload_bytes() - PAYLOAD_OVERHEAD_BYTES


def send_message(message: str, key: bytes, cover_dir=DEFAULT_COVER_DIR) -> bytes:
    """Encrypt `message`, hide it in an approved cover, return verified PNG bytes."""
    size = len(message.encode("utf-8"))
    if size > max_message_bytes():
        raise PayloadTooLargeError(
            f"Message is {size} bytes; the maximum is {max_message_bytes()} bytes."
        )
    payload = serialize_payload(encrypt_message(message, key))
    return embed_payload(payload, cover_dir=cover_dir)