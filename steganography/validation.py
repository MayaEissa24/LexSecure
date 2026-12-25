"""
validation.py - Cheap checks on an incoming stego image, before any model runs.
"""

import io

from PIL import Image, UnidentifiedImageError

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_SIZE = (256, 256)
MAX_PNG_BYTES = 5 * 1024 * 1024  # a 256x256 PNG is far smaller than this


class ImageValidationError(ValueError):
    """The image is not an acceptable LexSecure stego image."""


def validate_stego_png(png_bytes, expected_size=EXPECTED_SIZE) -> bytes:
    """Return the PNG bytes unchanged if they pass every check."""
    if not isinstance(png_bytes, (bytes, bytearray)):
        raise ImageValidationError("Image must be bytes.")
    png_bytes = bytes(png_bytes)

    if len(png_bytes) > MAX_PNG_BYTES:
        raise ImageValidationError("Image file is too large.")
    if not png_bytes.startswith(PNG_SIGNATURE):
        raise ImageValidationError("Only PNG images are supported.")

    try:
        with Image.open(io.BytesIO(png_bytes)) as img:
            if img.format != "PNG":
                raise ImageValidationError("Only PNG images are supported.")
            if img.size != tuple(expected_size):
                raise ImageValidationError("Image has the wrong size.")
            img.load()  # decodes fully, so truncated files are caught here
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
            Image.DecompressionBombError):
        raise ImageValidationError("Image could not be read.") from None

    return png_bytes