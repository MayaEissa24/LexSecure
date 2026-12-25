"""Connects the backend to the real GAN in ai_models/gan/inference.py.

The GAN always hides exactly capacity_bytes() bytes, and a few bits can come
back wrong. Use error_correction_service to prepare and repair the data.
"""

import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))  # so that ai_models can be imported

from ai_models.gan import inference  # noqa: E402

IS_MOCK = False


def capacity_bytes() -> int:
    return inference.get_capacity_bits() // 8


def embed(cover_file: bytes, payload: bytes) -> bytes:
    """Hide the payload in an image and return a 256x256 PNG file."""
    with Image.open(io.BytesIO(cover_file)) as image:
        cover = inference.prepare_cover(image)
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))
    stego = inference.generate_stego_image(cover, bits)
    output = io.BytesIO()
    stego.save(output, format="PNG")
    return output.getvalue()


def extract(stego_png: bytes) -> bytes:
    """Read the hidden bytes from a PNG made by embed()."""
    with Image.open(io.BytesIO(stego_png), formats=["PNG"]) as image:
        bits = inference.extract_bits(image)
    return np.packbits(bits).tobytes()
