"""Tests for integration/gan_adapter.py (uses Maya's real model and your covers)."""

import io
import json

import numpy as np
import pytest
from PIL import Image
from pathlib import Path

from integration.gan_adapter import (
    EmbeddingFailedError,
    ExtractionError,
    NoCoverAvailableError,
    PayloadTooLargeError,
    embed_payload,
    extract_payload,
    load_approved_covers,
)
from security.decryption import decrypt_message_to_text
from security.encryption import encrypt_message
from security.error_correction import max_payload_bytes
from security.key_management import generate_key
from security.payload import deserialize_payload, serialize_payload

needs_covers = pytest.mark.skipif(
    not Path("assets/covers/approved.json").exists(),
    reason="approved cover images are not available on this machine",
)

def make_payload(message="hello"):
    key = generate_key()
    return key, serialize_payload(encrypt_message(message, key))

@needs_covers
def test_embed_extract_round_trip():
    _, payload = make_payload("Court hearing moved to Tuesday.")
    png = embed_payload(payload)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert extract_payload(png) == payload

@needs_covers
def test_full_pipeline_with_decryption():
    key, payload = make_payload("سري: موعد الجلسة الثلاثاء")
    png = embed_payload(payload)
    recovered = deserialize_payload(extract_payload(png))
    assert decrypt_message_to_text(recovered, key) == "سري: موعد الجلسة الثلاثاء"

@needs_covers
def test_largest_message_round_trip():
    key = generate_key()
    payload = serialize_payload(encrypt_message("x" * 6587, key))
    assert len(payload) == max_payload_bytes()
    assert extract_payload(embed_payload(payload)) == payload


def test_too_large_payload_rejected():
    with pytest.raises(PayloadTooLargeError):
        embed_payload(b"\x00" * (max_payload_bytes() + 1))


@needs_covers
def test_wrong_key_still_fails_after_image_round_trip():
    from security.decryption import AuthenticationError
    _, payload = make_payload("secret")
    recovered = deserialize_payload(extract_payload(embed_payload(payload)))
    with pytest.raises(AuthenticationError):
        decrypt_message_to_text(recovered, generate_key())


def test_image_without_hidden_message_is_rejected():
    plain = Image.fromarray(np.random.default_rng(1).integers(0, 255, (256, 256, 3), dtype=np.uint8))
    buf = io.BytesIO()
    plain.save(buf, format="PNG")
    with pytest.raises(ExtractionError):
        extract_payload(buf.getvalue())


def test_garbage_bytes_rejected():
    with pytest.raises(ExtractionError):
        extract_payload(b"this is not an image")


def test_jpeg_rejected():
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (120, 80, 40)).save(buf, format="JPEG")
    with pytest.raises(ExtractionError):
        extract_payload(buf.getvalue())


def test_wrong_size_image_rejected():
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), (120, 80, 40)).save(buf, format="PNG")
    with pytest.raises(ExtractionError):
        extract_payload(buf.getvalue())

@needs_covers
def test_corrupted_png_rejected():
    _, payload = make_payload("hello")
    png = bytearray(embed_payload(payload))
    png[len(png) // 2: len(png) // 2 + 200] = b"\x00" * 200
    with pytest.raises(ExtractionError):
        extract_payload(bytes(png))


def test_missing_cover_folder(tmp_path):
    with pytest.raises(NoCoverAvailableError):
        load_approved_covers(tmp_path)
    with pytest.raises(NoCoverAvailableError):
        embed_payload(b"abc", cover_dir=tmp_path)


def test_unreliable_covers_cause_safe_failure(tmp_path):
    """A flat grey cover is known to be unsuitable; the verify loop must not return a bad image."""
    Image.new("RGB", (256, 256), (128, 128, 128)).save(tmp_path / "flat.png")
    (tmp_path / "approved.json").write_text(json.dumps({"approved": ["flat.png"]}))
    _, payload = make_payload("hello" * 400)
    try:
        png = embed_payload(payload, cover_dir=tmp_path)
    except EmbeddingFailedError:
        return  # acceptable: it refused rather than returning a broken image
    assert extract_payload(png) == payload  # or it succeeded and the image is truly valid
