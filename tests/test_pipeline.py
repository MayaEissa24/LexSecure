"""End-to-end tests: message -> encryption -> RS -> GAN -> PNG -> and back."""

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from integration.gan_adapter import (
    EmbeddingFailedError,
    NoCoverAvailableError,
    PayloadTooLargeError,
)
from integration.pipeline import (
    ERROR_MESSAGES,
    create_key,
    describe_send_error,
    message_limit_bytes,
    open_secure_message,
    send_secure_message,
)
from security.key_management import InvalidKeyError

needs_covers = pytest.mark.skipif(
    not Path("assets/covers/approved.json").exists(),
    reason="approved cover images are not available on this machine",
)


def test_create_key_returns_text_and_fingerprint():
    key_text, fingerprint = create_key()
    assert len(key_text) == 44 and key_text.endswith("=")
    assert len(fingerprint) == 9 and fingerprint[4] == "-"
    assert create_key()[0] != create_key()[0]


def test_message_limit():
    assert message_limit_bytes() == 6587


def test_invalid_key_text_is_reported_without_touching_the_image():
    result = open_secure_message(b"anything", "not a key")
    assert not result.ok and result.error_code == "invalid_key"
    assert result.message is None


def test_bad_image_reported_safely():
    key_text, _ = create_key()
    result = open_secure_message(b"not an image", key_text)
    assert not result.ok and result.error_code == "invalid_image"
    assert result.error_message == ERROR_MESSAGES["invalid_image"]


def test_plain_png_without_message_reported_safely():
    key_text, _ = create_key()
    buf = io.BytesIO()
    noise = np.random.default_rng(3).integers(0, 255, (256, 256, 3), dtype=np.uint8)
    Image.fromarray(noise).save(buf, format="PNG")
    result = open_secure_message(buf.getvalue(), key_text)
    assert not result.ok and result.error_code == "invalid_image"


def test_send_with_bad_key_raises_invalid_key():
    with pytest.raises(InvalidKeyError):
        send_secure_message("hello", "bad key")


def test_send_without_covers_raises(tmp_path):
    key_text, _ = create_key()
    with pytest.raises(NoCoverAvailableError):
        send_secure_message("hello", key_text, cover_dir=tmp_path)


def test_send_error_descriptions_are_generic():
    for error, code in [
        (InvalidKeyError("x"), "invalid_key"),
        (PayloadTooLargeError("x"), "message_too_large"),
        (NoCoverAvailableError("x"), "no_cover"),
        (EmbeddingFailedError("x"), "embedding_failed"),
    ]:
        assert describe_send_error(error) == ERROR_MESSAGES[code]
    assert "Something went wrong" in describe_send_error(RuntimeError("secret detail"))
    assert "secret detail" not in describe_send_error(RuntimeError("secret detail"))


@needs_covers
def test_full_pipeline_english():
    key_text, _ = create_key()
    message = "The settlement offer is 250,000 USD and expires Friday."
    png = send_secure_message(message, key_text)
    result = open_secure_message(png, key_text)
    assert result.ok and result.message == message
    assert result.error_code is None


@needs_covers
def test_full_pipeline_arabic():
    key_text, _ = create_key()
    message = "سري للغاية: تم تأجيل الجلسة إلى يوم الثلاثاء الساعة التاسعة."
    result = open_secure_message(send_secure_message(message, key_text), key_text)
    assert result.ok and result.message == message


@needs_covers
def test_full_pipeline_empty_message():
    key_text, _ = create_key()
    result = open_secure_message(send_secure_message("", key_text), key_text)
    assert result.ok and result.message == ""


@needs_covers
def test_wrong_key_gives_authentication_failure_and_no_message():
    key_text, _ = create_key()
    other_key, _ = create_key()
    png = send_secure_message("top secret", key_text)
    result = open_secure_message(png, other_key)
    assert not result.ok
    assert result.error_code == "authentication_failed"
    assert result.message is None
    assert "top secret" not in (result.error_message or "")


@needs_covers
def test_key_with_whitespace_from_copy_paste_still_works():
    key_text, _ = create_key()
    png = send_secure_message("hello", key_text)
    messy = "  " + key_text[:20] + "\n" + key_text[20:] + " \n"
    assert open_secure_message(png, messy).message == "hello"


@needs_covers
def test_modified_image_does_not_reveal_a_message():
    """Heavy tampering must end in a safe failure, never a wrong message."""
    key_text, _ = create_key()
    png = send_secure_message("do not leak", key_text)

    image = np.array(Image.open(io.BytesIO(png)).convert("RGB"))
    rng = np.random.default_rng(5)
    noise = rng.integers(-40, 41, image.shape)
    damaged = np.clip(image.astype(int) + noise, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(damaged).save(buf, format="PNG")

    result = open_secure_message(buf.getvalue(), key_text)
    assert result.message in (None, "do not leak")  # never any other text
    if not result.ok:
        assert result.error_code in ("invalid_image", "authentication_failed")


@needs_covers
def test_message_too_large_is_rejected_before_embedding():
    key_text, _ = create_key()
    with pytest.raises(PayloadTooLargeError):
        send_secure_message("x" * (message_limit_bytes() + 1), key_text)


@needs_covers
def test_two_sends_of_same_message_give_different_images():
    key_text, _ = create_key()
    a = send_secure_message("same text", key_text)
    b = send_secure_message("same text", key_text)
    assert a != b  # fresh nonce and random padding every time