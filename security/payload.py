"""
payload.py - Binary payload format for LexSecure.

Layout (big-endian):

    +--------+---------+----------------+-------+------------+-------+
    | "LXSP" | version | ciphertext len | nonce | ciphertext |  tag  |
    | 4 B    | 1 B     | 4 B            | 12 B  | N bytes    | 16 B  |
    +--------+---------+----------------+-------+------------+-------+

Bits are NumPy uint8 arrays containing only 0 and 1 (most significant bit
of each byte first). Padding may be appended after the payload; the length
field in the header lets the Decoder remove it exactly.
"""

import struct

import numpy as np

from security.encryption import NONCE_SIZE_BYTES, TAG_SIZE_BYTES, EncryptedMessage

MAGIC = b"LXSP"
FORMAT_VERSION = 1

_HEADER = struct.Struct(">4sBI")  # magic, version, ciphertext length
HEADER_SIZE_BYTES = _HEADER.size  # 9
HEADER_SIZE_BITS = HEADER_SIZE_BYTES * 8  # 72
PAYLOAD_OVERHEAD_BYTES = HEADER_SIZE_BYTES + NONCE_SIZE_BYTES + TAG_SIZE_BYTES  # 37

# Sanity limit so a corrupted length field cannot trigger a huge allocation.
MAX_CIPHERTEXT_BYTES = 10 * 1024 * 1024


class PayloadError(ValueError):
    """Raised when a payload or bit sequence is malformed."""


# ----------------------------------------------------------------------
# Bytes <-> bits
# ----------------------------------------------------------------------

def _as_bit_array(bits) -> np.ndarray:
    """Validate a sequence of bits and return it as a 1-D uint8 array."""
    arr = np.asarray(bits)
    if arr.ndim != 1:
        raise PayloadError("Bits must be a one-dimensional sequence.")
    if arr.size == 0:
        return np.zeros(0, dtype=np.uint8)
    if arr.dtype.kind not in "biu":
        raise PayloadError("Bits must be integers (0 or 1).")
    if np.any((arr != 0) & (arr != 1)):
        raise PayloadError("Bits must contain only 0 and 1.")
    return arr.astype(np.uint8)


def bytes_to_bits(data) -> np.ndarray:
    """Convert bytes to a uint8 array of 0/1 values (8 bits per byte)."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise PayloadError("Data must be bytes.")
    return np.unpackbits(np.frombuffer(bytes(data), dtype=np.uint8))


def bits_to_bytes(bits) -> bytes:
    """Convert bits back to bytes. The bit count must be a multiple of 8."""
    arr = _as_bit_array(bits)
    if arr.size % 8 != 0:
        raise PayloadError("Bit count must be a multiple of 8.")
    return np.packbits(arr).tobytes()


# ----------------------------------------------------------------------
# Serialization
# ----------------------------------------------------------------------

def serialize_payload(encrypted: EncryptedMessage) -> bytes:
    """Pack an EncryptedMessage into one byte string."""
    if len(encrypted.nonce) != NONCE_SIZE_BYTES:
        raise PayloadError("Nonce has the wrong size.")
    if len(encrypted.tag) != TAG_SIZE_BYTES:
        raise PayloadError("Tag has the wrong size.")
    if len(encrypted.ciphertext) > MAX_CIPHERTEXT_BYTES:
        raise PayloadError("Message is too large.")

    header = _HEADER.pack(MAGIC, FORMAT_VERSION, len(encrypted.ciphertext))
    return header + encrypted.nonce + encrypted.ciphertext + encrypted.tag


def payload_size_from_header(data) -> int:
    """Read the header and return the TOTAL payload size in bytes.

    `data` must contain at least the first 9 bytes. This is how the Decoder
    learns how many bits to read before it has the whole payload.
    """
    if len(data) < HEADER_SIZE_BYTES:
        raise PayloadError("Not enough data to read the payload header.")

    magic, version, ciphertext_len = _HEADER.unpack_from(bytes(data[:HEADER_SIZE_BYTES]))
    if magic != MAGIC:
        raise PayloadError("Not a LexSecure payload.")
    if version != FORMAT_VERSION:
        raise PayloadError("Unsupported payload version.")
    if ciphertext_len > MAX_CIPHERTEXT_BYTES:
        raise PayloadError("Payload length field is invalid.")

    return PAYLOAD_OVERHEAD_BYTES + ciphertext_len


def deserialize_payload(data) -> EncryptedMessage:
    """Unpack bytes into an EncryptedMessage. The length must match exactly."""
    if not isinstance(data, (bytes, bytearray)):
        raise PayloadError("Payload must be bytes.")
    data = bytes(data)

    total = payload_size_from_header(data)
    if len(data) != total:
        raise PayloadError("Payload length does not match its header.")

    nonce_start = HEADER_SIZE_BYTES
    ciphertext_start = nonce_start + NONCE_SIZE_BYTES
    tag_start = total - TAG_SIZE_BYTES

    return EncryptedMessage(
        nonce=data[nonce_start:ciphertext_start],
        ciphertext=data[ciphertext_start:tag_start],
        tag=data[tag_start:],
    )


# ----------------------------------------------------------------------
# Padding
# ----------------------------------------------------------------------

def pad_bits(bits, target_length: int) -> np.ndarray:
    """Append zero bits until the sequence has `target_length` bits."""
    arr = _as_bit_array(bits)
    if target_length < arr.size:
        raise PayloadError("Payload is longer than the target length.")
    filler = np.zeros(target_length - arr.size, dtype=np.uint8)
    return np.concatenate([arr, filler])


def strip_padding(data) -> bytes:
    """Remove trailing padding bytes, using the length in the header."""
    total = payload_size_from_header(data)
    if len(data) < total:
        raise PayloadError("Payload is shorter than its header says.")
    return bytes(data[:total])


def strip_padding_bits(bits) -> np.ndarray:
    """Remove trailing padding bits, using the length in the header.

    The padding's content is irrelevant, only the header's length is used.
    """
    arr = _as_bit_array(bits)
    if arr.size < HEADER_SIZE_BITS:
        raise PayloadError("Not enough bits to read the payload header.")

    total_bytes = payload_size_from_header(bits_to_bytes(arr[:HEADER_SIZE_BITS]))
    total_bits = total_bytes * 8
    if arr.size < total_bits:
        raise PayloadError("Bit sequence is shorter than its header says.")
    return arr[:total_bits]


# ----------------------------------------------------------------------
# Convenience wrappers: EncryptedMessage <-> bits
# ----------------------------------------------------------------------

def payload_to_bits(encrypted: EncryptedMessage) -> np.ndarray:
    """EncryptedMessage -> bits, ready for embedding."""
    return bytes_to_bits(serialize_payload(encrypted))


def bits_to_payload(bits) -> EncryptedMessage:
    """Extracted bits (padding allowed) -> EncryptedMessage."""
    return deserialize_payload(bits_to_bytes(strip_padding_bits(bits)))