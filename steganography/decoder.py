"""
decoder.py - Receiver side: stego PNG bytes + key -> message text.

The text is returned ONLY if AES-GCM authentication succeeds.
"""

from integration.gan_adapter import ExtractionError, extract_payload
from security.decryption import decrypt_message_to_text
from security.payload import PayloadError, deserialize_payload
from steganography.validation import ImageValidationError, validate_stego_png


def receive_payload(png_bytes: bytes) -> bytes:
    """Image -> repaired payload bytes (still encrypted). Raises ExtractionError."""
    try:
        validate_stego_png(png_bytes)
    except ImageValidationError:
        raise ExtractionError("Image is not a valid LexSecure image.") from None
    return extract_payload(png_bytes)


def receive_and_decrypt(png_bytes: bytes, key: bytes) -> str:
    """Image + key -> original message.

    Raises ExtractionError (bad image) or AuthenticationError (wrong key or
    modified data). Both messages are generic.
    """
    payload = receive_payload(png_bytes)
    try:
        encrypted = deserialize_payload(payload)
    except PayloadError:
        raise ExtractionError("No valid hidden message could be recovered.") from None
    return decrypt_message_to_text(encrypted, key)