"""Tests for security/payload.py"""

import dataclasses
import os
import struct

import numpy as np
import pytest

from security.decryption import AuthenticationError, decrypt_message_to_text
from security.encryption import encrypt_message
from security.key_management import generate_key
from security.payload import (
    FORMAT_VERSION,
    HEADER_SIZE_BITS,
    HEADER_SIZE_BYTES,
    MAGIC,
    MAX_CIPHERTEXT_BYTES,
    PAYLOAD_OVERHEAD_BYTES,
    PayloadError,
    bits_to_bytes,
    bits_to_payload,
    bytes_to_bits,
    deserialize_payload,
    pad_bits,
    payload_size_from_header,
    payload_to_bits,
    serialize_payload,
    strip_padding,
    strip_padding_bits,
)


def make_encrypted(message="hello"):
    key = generate_key()
    return key, encrypt_message(message, key)


# ---------- bytes <-> bits ----------

def test_bytes_to_bits_known_value():
    assert bytes_to_bits(b"\x01\xff").tolist() == [0] * 7 + [1] + [1] * 8


def test_bits_to_bytes_known_value():
    assert bits_to_bytes([0] * 7 + [1] + [1] * 8) == b"\x01\xff"


def test_all_256_byte_values_round_trip():
    data = bytes(range(256))
    assert bits_to_bytes(bytes_to_bits(data)) == data


@pytest.mark.parametrize("size", [0, 1, 2, 15, 16, 17, 1000, 4096])
def test_round_trip_various_sizes(size):
    data = os.urandom(size)
    bits = bytes_to_bits(data)
    assert len(bits) == size * 8
    assert bits_to_bytes(bits) == data


def test_bits_contain_only_zero_and_one():
    bits = bytes_to_bits(os.urandom(100))
    assert bits.dtype == np.uint8
    assert len(bits) == 800
    assert set(np.unique(bits).tolist()) <= {0, 1}


def test_bits_to_bytes_rejects_non_multiple_of_8():
    with pytest.raises(PayloadError):
        bits_to_bytes([0, 1, 0])


@pytest.mark.parametrize(
    "bad_bits",
    [
        [0, 0, 0, 0, 0, 0, 0, 2],
        [0, 0, 0, 0, 0, 0, 0, -1],
        [0, 0, 0, 0, 0, 0, 0, 0.5],
    ],
)
def test_bits_to_bytes_rejects_bad_values(bad_bits):
    with pytest.raises(PayloadError):
        bits_to_bytes(bad_bits)


def test_bits_to_bytes_rejects_2d_array():
    with pytest.raises(PayloadError):
        bits_to_bytes(np.zeros((2, 8), dtype=np.uint8))


def test_bytes_to_bits_rejects_text():
    with pytest.raises(PayloadError):
        bytes_to_bits("abc")


def test_bits_to_bytes_accepts_list_and_bool_array():
    assert bits_to_bytes([0] * 7 + [1]) == b"\x01"
    assert bits_to_bytes(np.array([False] * 7 + [True])) == b"\x01"


# ---------- payload format ----------

def test_serialize_layout():
    _, enc = make_encrypted("hello")
    data = serialize_payload(enc)
    assert data[:4] == MAGIC
    assert data[4] == FORMAT_VERSION
    assert struct.unpack(">I", data[5:9])[0] == len(enc.ciphertext) == 5
    assert data[9:21] == enc.nonce
    assert data[21:26] == enc.ciphertext
    assert data[-16:] == enc.tag
    assert len(data) == 9 + 12 + 5 + 16


def test_overhead_is_37_bytes():
    _, enc = make_encrypted("")
    assert len(serialize_payload(enc)) == PAYLOAD_OVERHEAD_BYTES == 37


@pytest.mark.parametrize("message", ["", "a", "hello" * 100, "سري للغاية"])
def test_serialize_round_trip(message):
    _, enc = make_encrypted(message)
    assert deserialize_payload(serialize_payload(enc)) == enc


def test_round_trip_through_bits():
    _, enc = make_encrypted("through the bits")
    assert bits_to_payload(payload_to_bits(enc)) == enc


def test_encrypt_serialize_deserialize_decrypt():
    key, enc = make_encrypted("Meet at the courthouse at 9.")
    restored = deserialize_payload(serialize_payload(enc))
    assert decrypt_message_to_text(restored, key) == "Meet at the courthouse at 9."


def test_payload_size_from_header():
    _, enc = make_encrypted("hello")
    data = serialize_payload(enc)
    assert payload_size_from_header(data[:HEADER_SIZE_BYTES]) == len(data)
    assert payload_size_from_header(data) == len(data)


# ---------- invalid payloads ----------

def test_deserialize_rejects_bad_magic():
    _, enc = make_encrypted()
    data = bytearray(serialize_payload(enc))
    data[0] ^= 0xFF
    with pytest.raises(PayloadError):
        deserialize_payload(bytes(data))


def test_deserialize_rejects_unknown_version():
    _, enc = make_encrypted()
    data = bytearray(serialize_payload(enc))
    data[4] = 99
    with pytest.raises(PayloadError):
        deserialize_payload(bytes(data))


@pytest.mark.parametrize("keep", [0, 5, 20, -1])
def test_deserialize_rejects_truncated(keep):
    _, enc = make_encrypted("some message")
    data = serialize_payload(enc)
    with pytest.raises(PayloadError):
        deserialize_payload(data[:keep])


def test_deserialize_rejects_trailing_bytes():
    _, enc = make_encrypted()
    with pytest.raises(PayloadError):
        deserialize_payload(serialize_payload(enc) + b"\x00")


def test_deserialize_rejects_absurd_length():
    header = struct.pack(">4sBI", MAGIC, FORMAT_VERSION, 0xFFFFFFFF)
    assert 0xFFFFFFFF > MAX_CIPHERTEXT_BYTES
    with pytest.raises(PayloadError):
        deserialize_payload(header + b"\x00" * 40)


def test_serialize_rejects_wrong_field_sizes():
    _, enc = make_encrypted()
    with pytest.raises(PayloadError):
        serialize_payload(dataclasses.replace(enc, nonce=b"short"))
    with pytest.raises(PayloadError):
        serialize_payload(dataclasses.replace(enc, tag=b"short"))


# ---------- padding ----------

def test_pad_bits_to_target():
    bits = bytes_to_bits(b"\xff")
    padded = pad_bits(bits, 20)
    assert len(padded) == 20
    assert padded[:8].tolist() == [1] * 8
    assert padded[8:].tolist() == [0] * 12


def test_pad_bits_rejects_too_long():
    with pytest.raises(PayloadError):
        pad_bits(bytes_to_bits(b"\xff\xff"), 8)


def test_strip_padding_bytes():
    _, enc = make_encrypted("hello")
    data = serialize_payload(enc)
    assert strip_padding(data + b"\x00" * 10) == data
    assert strip_padding(data + os.urandom(10)) == data


@pytest.mark.parametrize("size", [0, 1, 100, 5000])
def test_strip_padding_bits_recovers_payload(size):
    _, enc = make_encrypted("x" * size)
    bits = payload_to_bits(enc)
    # Padding of ones (not zeros) proves removal uses the header, not the filler value.
    padded = np.concatenate([bits, np.ones(123, dtype=np.uint8)])
    assert np.array_equal(strip_padding_bits(padded), bits)
    assert bits_to_payload(padded) == enc


def test_strip_padding_rejects_short_input():
    with pytest.raises(PayloadError):
        strip_padding_bits(np.zeros(10, dtype=np.uint8))
    with pytest.raises(PayloadError):
        strip_padding(b"\x00" * 3)


def test_strip_padding_rejects_truncated_payload():
    _, enc = make_encrypted("hello")
    bits = payload_to_bits(enc)
    with pytest.raises(PayloadError):
        strip_padding_bits(bits[:-8])
    assert len(bits) > HEADER_SIZE_BITS


# ---------- corruption is caught by authentication ----------

def test_corrupted_ciphertext_byte_detected_by_decryption():
    key, enc = make_encrypted("transfer 1000 USD")
    data = bytearray(serialize_payload(enc))
    data[HEADER_SIZE_BYTES + 12] ^= 1  # first ciphertext byte
    corrupted = deserialize_payload(bytes(data))  # format is still valid...
    with pytest.raises(AuthenticationError):       # ...but the tag check fails
        decrypt_message_to_text(corrupted, key)