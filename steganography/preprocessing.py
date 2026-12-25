"""
preprocessing.py - Cover and image helpers. Maya's prepare_cover() does the
real resizing, so the sender and receiver always use identical rules.
"""

import io
from pathlib import Path

from PIL import Image


def load_cover(path):
    """Open a photo and convert it to a 256x256 RGB image for the GAN."""
    from ai_models.gan.inference import prepare_cover  # lazy: avoids loading torch
    with Image.open(Path(path)) as img:
        return prepare_cover(img)


def image_to_png_bytes(image) -> bytes:
    """Save a PIL image as PNG (lossless) and return the file bytes."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()