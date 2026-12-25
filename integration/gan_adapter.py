"""
gan_adapter.py - The ONLY place that talks to Maya's GAN.

Sending:   payload bytes -> Reed-Solomon frame -> bits -> GAN -> PNG bytes
Receiving: PNG bytes -> GAN decoder -> bits -> Reed-Solomon repair -> payload bytes

Every embedding is verified before it is returned: we extract and repair our
own image, and compare with what we meant to send. If that fails, another
approved cover is tried.
"""

import io
import json
import secrets
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from security.error_correction import (
    ErrorCorrectionError,
    bits_to_frame,
    decode_frame,
    encode_frame,
    frame_to_bits,
    max_payload_bytes,
)

DEFAULT_COVER_DIR = Path("assets/covers")
MAX_ATTEMPTS = 5


class StegoError(Exception):
    """Base class for embedding / extraction failures."""


class PayloadTooLargeError(StegoError):
    """The payload does not fit in one image."""


class NoCoverAvailableError(StegoError):
    """No approved cover images were found."""


class EmbeddingFailedError(StegoError):
    """Every attempt failed the verification check."""


class ExtractionError(StegoError):
    """The image is invalid or the hidden data could not be recovered."""


def _gan():
    """Import Maya's module lazily, so tests that don't need it stay fast."""
    from ai_models.gan import inference
    return inference


def load_approved_covers(cover_dir=DEFAULT_COVER_DIR):
    """Return the list of approved cover paths (from approved.json)."""
    cover_dir = Path(cover_dir)
    manifest = cover_dir / "approved.json"
    if not manifest.exists():
        raise NoCoverAvailableError(
            f"No approved.json in {cover_dir}. Run: python -m examples.screen_covers"
        )
    names = json.loads(manifest.read_text()).get("approved", [])
    paths = [cover_dir / n for n in names if (cover_dir / n).exists()]
    if not paths:
        raise NoCoverAvailableError("No approved cover images found.")
    return paths


def embed_payload(payload: bytes, cover_dir=DEFAULT_COVER_DIR, max_attempts=MAX_ATTEMPTS) -> bytes:
    """Hide `payload` in an approved cover. Returns PNG file bytes.

    Verifies every result before returning it.
    """
    payload = bytes(payload)
    if len(payload) > max_payload_bytes():
        raise PayloadTooLargeError(
            f"Message is too large: {len(payload)} bytes, maximum is {max_payload_bytes()}."
        )

    gan = _gan()
    covers = load_approved_covers(cover_dir)
    remaining = list(covers)

    for _ in range(min(max_attempts, len(covers))):
        cover_path = remaining.pop(secrets.randbelow(len(remaining)))
        cover = gan.prepare_cover(Image.open(cover_path))

        # A fresh frame each attempt: new random padding.
        frame = encode_frame(payload)
        stego = gan.generate_stego_image(cover, frame_to_bits(frame))

        buffer = io.BytesIO()
        stego.save(buffer, format="PNG")
        png_bytes = buffer.getvalue()

        try:
            if extract_payload(png_bytes) == payload:
                return png_bytes
        except ExtractionError:
            pass  # try the next cover

    raise EmbeddingFailedError("Could not create a verified image. Please try again.")


def extract_payload(png_bytes: bytes) -> bytes:
    """Recover the payload bytes from a stego PNG. Raises ExtractionError."""
    try:
        image = Image.open(io.BytesIO(png_bytes))
        image.load()
        if image.format != "PNG":
            raise ExtractionError("Only PNG images are supported.")
        image = image.convert("RGB")
        if image.size != tuple(_gan().get_image_size()):
            raise ExtractionError("Image has the wrong size.")
    except ExtractionError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise ExtractionError("Image could not be read.") from None

    bits = _gan().extract_bits(image)
    try:
        return decode_frame(bits_to_frame(bits))
    except ErrorCorrectionError:
        raise ExtractionError("No valid hidden message could be recovered.") from None