"""Real GAN + temporary error correction, using images made by the test."""

import io

import numpy as np
import pytest
from PIL import Image

from services import error_correction_service as ec
from services import gan_service

FRAME = 8192


def png(pixels) -> bytes:
    output = io.BytesIO()
    Image.fromarray(np.asarray(pixels, dtype=np.uint8)).save(output, format="PNG")
    return output.getvalue()


def gradient(height=256, width=256) -> bytes:
    y, x = np.mgrid[0:height, 0:width]
    return png(np.stack([x % 256, y % 256, (x + y) // 4 % 256], axis=2))


def damage(frame: bytes, wrong_bytes: int) -> bytes:
    """Change this many bytes in the first block."""
    return bytes(b ^ 0xFF if i < wrong_bytes else b for i, b in enumerate(frame))


def test_gan_capacity():
    assert gan_service.capacity_bytes() == FRAME


@pytest.mark.parametrize("size", [0, 1, 500, ec.max_data_bytes(FRAME)])
def test_exact_data_comes_back_from_a_png(size):
    data = np.random.default_rng(size).bytes(size)
    stego = gan_service.embed(gradient(), ec.encode(data, FRAME))

    with Image.open(io.BytesIO(stego)) as image:
        assert (image.format, image.mode, image.size) == ("PNG", "RGB", (256, 256))
    assert ec.decode(gan_service.extract(stego)) == data


def test_other_image_sizes_are_prepared():
    stego = gan_service.embed(gradient(480, 640), ec.encode(b"hello", FRAME))
    assert ec.decode(gan_service.extract(stego)) == b"hello"


def test_image_without_a_message_is_refused():
    with pytest.raises(ec.CorrectionError):
        ec.decode(gan_service.extract(gradient()))


def test_length_keeps_zero_bytes_at_the_end():
    data = b"abc\x00\x00\x00"
    frame = ec.encode(data, FRAME)
    assert len(frame) == FRAME
    assert ec.decode(frame) == data


def test_repair_limit_is_64_bytes_per_block():
    frame = ec.encode(b"secret bytes", FRAME)
    assert ec.decode(damage(frame, 64)) == b"secret bytes"
    with pytest.raises(ec.CorrectionError):
        ec.decode(damage(frame, 65))


def test_too_much_data_is_refused():
    with pytest.raises(ec.DataTooLongError):
        ec.encode(b"x" * (ec.max_data_bytes(FRAME) + 1), FRAME)
