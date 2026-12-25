"""TEMPORARY: Reed-Solomon error correction, until the team confirms its own.

To replace it, keep the same three functions: max_data_bytes, encode, decode.

A frame is the fixed number of bytes that the GAN hides:
    blocks of 255 bytes = 127 data bytes + 128 repair bytes
The data bytes of all blocks together hold:
    real length (4 bytes) + CRC32 check (4 bytes) + data + random filling
This is not encryption. Encrypt the data before calling encode().
"""

import os
import struct
import zlib

from reedsolo import ReedSolomonError, RSCodec

IS_TEMPORARY = True
BLOCK_BYTES = 255
REPAIR_BYTES = 128  # repairs up to 64 wrong bytes in every block
DATA_BYTES = BLOCK_BYTES - REPAIR_BYTES
HEADER = struct.Struct(">II")  # length, CRC32

_codec = RSCodec(REPAIR_BYTES)


class DataTooLongError(ValueError):
    """The data does not fit in one image."""


class CorrectionError(ValueError):
    """The data has too many errors to repair, or there is no message."""


def max_data_bytes(frame_size: int) -> int:
    return frame_size // BLOCK_BYTES * DATA_BYTES - HEADER.size


def encode(data: bytes, frame_size: int) -> bytes:
    """Add the length and repair bytes. The result has exactly frame_size bytes."""
    limit = max_data_bytes(frame_size)
    if len(data) > limit:
        raise DataTooLongError(f"The data has {len(data)} bytes; the limit is {limit}.")
    filling = os.urandom(limit - len(data))
    blocks = _codec.encode(HEADER.pack(len(data), zlib.crc32(data)) + data + filling)
    return bytes(blocks) + os.urandom(frame_size - len(blocks))


def decode(frame: bytes) -> bytes:
    """Repair the frame and return exactly the original data."""
    used = len(frame) // BLOCK_BYTES * BLOCK_BYTES
    try:
        content = bytes(_codec.decode(frame[:used])[0])
    except ReedSolomonError:
        raise CorrectionError("No readable message was found in this image.") from None
    length, checksum = HEADER.unpack_from(content)
    data = content[HEADER.size : HEADER.size + length]
    if len(data) != length or zlib.crc32(data) != checksum:
        raise CorrectionError("No readable message was found in this image.")
    return data
