"""
error_correction.py - Reed-Solomon layer between the payload and the GAN.

Maya's decoder returns a few wrong bits per image, and AES-GCM rejects a
message if even one bit is wrong. So the payload is wrapped in Reed-Solomon
blocks BEFORE embedding, and repaired AFTER extraction, before AES sees it.

Frame layout (default: 8192 bytes = 65,536 bits = one 256x256 image):

    block 0 | block 1 | ... | block 31 | spare bytes
    each block = 255 bytes = 207 data bytes + 48 parity bytes
    (48 parity bytes repair up to 24 wrong bytes per block)

The data bytes of all blocks, in order, hold: payload + random padding.
The payload header (security/payload.py) gives the true payload length,
so the receiver decodes only the blocks that are really used.
"""

import os

import reedsolo

from security.payload import HEADER_SIZE_BYTES, PayloadError, payload_size_from_header
from security.payload import bits_to_bytes, bytes_to_bits

BLOCK_SIZE = 255            # Reed-Solomon block size in bytes (GF(256) limit)
DEFAULT_NSYM = 48           # parity bytes per block -> repairs 24 wrong bytes
DEFAULT_FRAME_BYTES = 8192  # 65,536 bits, Maya's current capacity


class ErrorCorrectionError(Exception):
    """Raised when a frame cannot be built or repaired."""


def _layout(frame_bytes: int, nsym: int):
    """Return (data bytes per block, number of blocks) and validate."""
    if not isinstance(nsym, int) or not (2 <= nsym < BLOCK_SIZE - HEADER_SIZE_BYTES):
        raise ValueError("nsym is out of range.")
    n_blocks = frame_bytes // BLOCK_SIZE
    if n_blocks < 1:
        raise ValueError("Frame is smaller than one block.")
    return BLOCK_SIZE - nsym, n_blocks


def max_payload_bytes(frame_bytes: int = DEFAULT_FRAME_BYTES, nsym: int = DEFAULT_NSYM) -> int:
    """Largest payload (header included) that fits in one frame."""
    data_per_block, n_blocks = _layout(frame_bytes, nsym)
    return data_per_block * n_blocks


def encode_frame(payload: bytes, frame_bytes: int = DEFAULT_FRAME_BYTES,
                 nsym: int = DEFAULT_NSYM) -> bytes:
    """Payload bytes -> a protected frame of exactly `frame_bytes` bytes."""
    data_per_block, n_blocks = _layout(frame_bytes, nsym)
    capacity = data_per_block * n_blocks
    payload = bytes(payload)

    if len(payload) > capacity:
        raise ErrorCorrectionError(
            f"Payload is too large for one image: {len(payload)} bytes, "
            f"maximum is {capacity}."
        )

    padded = payload + os.urandom(capacity - len(payload))
    codec = reedsolo.RSCodec(nsym)
    coded = b"".join(
        bytes(codec.encode(padded[i * data_per_block:(i + 1) * data_per_block]))
        for i in range(n_blocks)
    )
    return coded + os.urandom(frame_bytes - len(coded))


def decode_frame(frame: bytes, nsym: int = DEFAULT_NSYM) -> bytes:
    """Protected frame -> payload bytes (exact length, padding removed)."""
    frame = bytes(frame)
    data_per_block, n_blocks = _layout(len(frame), nsym)
    codec = reedsolo.RSCodec(nsym)

    def decode_block(index: int) -> bytes:
        block = frame[index * BLOCK_SIZE:(index + 1) * BLOCK_SIZE]
        try:
            return bytes(codec.decode(block)[0])
        except reedsolo.ReedSolomonError:
            raise ErrorCorrectionError("Error correction failed.") from None

    first = decode_block(0)
    try:
        total = payload_size_from_header(first)
    except PayloadError:
        raise ErrorCorrectionError("Error correction failed.") from None
    if total > data_per_block * n_blocks:
        raise ErrorCorrectionError("Error correction failed.")

    blocks_needed = -(-total // data_per_block)  # ceiling division
    data = first + b"".join(decode_block(i) for i in range(1, blocks_needed))
    return data[:total]


# ----------------------------------------------------------------------
# Convenience wrappers: frame <-> bits (what the GAN needs)
# ----------------------------------------------------------------------

def frame_to_bits(frame: bytes):
    """Frame bytes -> 0/1 array, ready for generate_stego_image()."""
    return bytes_to_bits(frame)


def bits_to_frame(bits) -> bytes:
    """Bits from extract_bits() -> frame bytes."""
    return bits_to_bytes(bits)