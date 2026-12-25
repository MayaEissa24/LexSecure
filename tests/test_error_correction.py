"""Tests for security/error_correction.py"""

import random

import numpy as np
import pytest

from security.decryption import decrypt_message_to_text
from security.encryption import encrypt_message
from security.error_correction import (
    BLOCK_SIZE,
    DEFAULT_FRAME_BYTES,
    ErrorCorrectionError,
    bits_to_frame,
    decode_frame,
    encode_frame,
    frame_to_bits,
    max_payload_bytes,
)
from security.key_management import generate_key
from security.payload import bits_to_payload, deserialize_payload, payload_to_bits, serialize_payload


def make_payload(message="hello"):
    key = generate_key()
    enc = encrypt_message(message, key)
    return key, enc, serialize_payload(enc)


def corrupt(frame, block, count, seed=1):
    """XOR `count` random bytes inside one 255-byte block with nonzero values."""
    rng = random.Random(seed)
    data = bytearray(frame)
    for pos in rng.sample(range(BLOCK_SIZE), count):
        data[block * BLOCK_SIZE + pos] ^= rng.randint(1, 255)
    return bytes(data)


def test_frame_size_and_capacity():
    _, _, payload = make_payload()
    assert len(encode_frame(payload)) == DEFAULT_FRAME_BYTES == 8192
    assert max_payload_bytes() == 32 * 207 == 6624


@pytest.mark.parametrize("size", [0, 1, 100, 3000, 6587])
def test_round_trip_various_message_sizes(size):
    _, _, payload = make_payload("x" * size)
    assert decode_frame(encode_frame(payload)) == payload


def test_largest_message_fits():
    _, _, payload = make_payload("x" * 6587)
    assert len(payload) == max_payload_bytes()


def test_too_large_payload_rejected():
    _, _, payload = make_payload("x" * 6588)
    with pytest.raises(ErrorCorrectionError):
        encode_frame(payload)


def test_repairs_24_wrong_bytes_in_every_used_block():
    _, _, payload = make_payload("y" * 1000)  # 1037 bytes -> 6 blocks used
    frame = encode_frame(payload)
    for block in range(32):
        frame = corrupt(frame, block, 24, seed=block)
    assert decode_frame(frame) == payload


def test_too_many_errors_fail_safely():
    _, _, payload = make_payload("hello")
    frame = corrupt(encode_frame(payload), block=0, count=60)
    with pytest.raises(ErrorCorrectionError):
        decode_frame(frame)


def test_garbage_in_unused_blocks_is_ignored():
    _, _, payload = make_payload("short message")  # uses block 0 only
    frame = encode_frame(payload)
    for block in range(1, 32):
        frame = corrupt(frame, block, 100, seed=block)
    assert decode_frame(frame) == payload


def test_padding_is_random_not_zero():
    _, _, payload = make_payload("hello")
    a, b = encode_frame(payload), encode_frame(payload)
    assert a[-32:] != b[-32:]
    assert a != b


def test_all_zero_frame_rejected():
    with pytest.raises(ErrorCorrectionError):
        decode_frame(bytes(8192))


def test_random_frame_rejected():
    rng = random.Random(7)
    with pytest.raises(ErrorCorrectionError):
        decode_frame(bytes(rng.randrange(256) for _ in range(8192)))


def test_bad_parity_setting_rejected():
    with pytest.raises(ValueError):
        encode_frame(b"abc", nsym=0)


def test_bits_round_trip():
    _, _, payload = make_payload("bits")
    frame = encode_frame(payload)
    bits = frame_to_bits(frame)
    assert len(bits) == 65536 and bits.dtype == np.uint8
    assert bits_to_frame(bits) == frame


def test_full_chain_with_errors_then_decrypt():
    key, enc, payload = make_payload("Court filing deadline: 14 January.")
    frame = encode_frame(payload)
    frame = corrupt(frame, block=0, count=24)
    recovered = deserialize_payload(decode_frame(frame))
    assert recovered == enc
    assert decrypt_message_to_text(recovered, key) == "Court filing deadline: 14 January."


def test_works_with_payload_module_bits():
    _, enc, payload = make_payload("link check")
    assert bits_to_payload(payload_to_bits(enc)) == enc
    assert decode_frame(encode_frame(payload)) == payload