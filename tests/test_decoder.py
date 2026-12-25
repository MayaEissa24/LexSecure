"""Tests for the steganography/ public API."""

import io
from pathlib import Path

import pytest
from PIL import Image

from integration.gan_adapter import ExtractionError, PayloadTooLargeError
from security.decryption import AuthenticationError
from security.key_management import generate_key
from steganography.decoder import receive_and_decrypt, receive_payload
from steganography.encoder_interface import max_message_bytes, send_message
from steganography.validation import (
    MAX_PNG_BYTES,
    PNG_SIGNATURE,
    ImageValidationError,
    validate_stego_png,
)

needs_covers = pytest.mark.skipif(
    not Path("assets/covers/approved.json").exists(),
    reason="approved cover images are not available on this machine",
)


def png(size=(256, 256)):
    buf = io.BytesIO()
    Image.new("RGB", size, (90, 120, 150)).save(buf, format="PNG")
    return buf.getvalue()


# ---------- validation (no model needed) ----------

def test_validation_accepts_good_png():
    data = png()
    assert validate_stego_png(data) == data


def test_validation_rejects_non_bytes():
    with pytest.raises(ImageValidationError):
        validate_stego_png("not bytes")


def test_validation_rejects_jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (256, 256)).save(buf, format="JPEG")
    with pytest.raises(ImageValidationError):
        validate_stego_png(buf.getvalue())


def test_validation_rejects_wrong_size():
    with pytest.raises(ImageValidationError):
        validate_stego_png(png((100, 100)))


def test_validation_rejects_garbage_and_truncated():
    with pytest.raises(ImageValidationError):
        validate_stego_png(b"hello")
    with pytest.raises(ImageValidationError):
        validate_stego_png(png()[:60])


def test_validation_rejects_oversized_file():
    with pytest.raises(ImageValidationError):
        validate_stego_png(PNG_SIGNATURE + b"\x00" * MAX_PNG_BYTES)


def test_decoder_rejects_bad_image_safely():
    with pytest.raises(ExtractionError):
        receive_payload(b"not an image")


# ---------- full sender/receiver API (uses the real GAN) ----------

def test_max_message_bytes():
    assert max_message_bytes() == 6587


@needs_covers
def test_send_and_receive():
    key = generate_key()
    image = send_message("Hearing moved to Tuesday 9 AM.", key)
    assert receive_and_decrypt(image, key) == "Hearing moved to Tuesday 9 AM."


@needs_covers
def test_send_and_receive_arabic():
    key = generate_key()
    text = "سري للغاية: موعد الجلسة الثلاثاء"
    assert receive_and_decrypt(send_message(text, key), key) == text


@needs_covers
def test_wrong_key_is_rejected():
    image = send_message("secret", generate_key())
    with pytest.raises(AuthenticationError):
        receive_and_decrypt(image, generate_key())


@needs_covers
def test_largest_message_fits_and_one_more_byte_does_not():
    key = generate_key()
    assert receive_and_decrypt(send_message("x" * 6587, key), key) == "x" * 6587
    with pytest.raises(PayloadTooLargeError):
        send_message("x" * 6588, key)


def test_size_limit_counts_bytes_not_characters():
    key = generate_key()
    with pytest.raises(PayloadTooLargeError):
        send_message("س" * 3300, key)  # 3,300 characters = 6,600 bytes