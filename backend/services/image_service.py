"""Checks uploaded images and stores PNG files."""

import io
import logging
import uuid
import warnings

from fastapi import HTTPException, UploadFile, status
from PIL import Image

from database.connection import get_settings

logger = logging.getLogger("uvicorn.error")

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000
IMAGE_SIZE = (256, 256)


def read_upload(upload: UploadFile, formats: tuple[str, ...], exact_size: bool = False) -> bytes:
    """Return the file if it is a safe, readable image. The real content is checked."""
    data = upload.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The image is larger than 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=formats) as image:
                size = image.size
                if size[0] * size[1] <= MAX_PIXELS:
                    image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Please choose a valid {' or '.join(formats)} image.",
        ) from None
    if size[0] * size[1] > MAX_PIXELS:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The image has too many pixels.")
    if exact_size and size != IMAGE_SIZE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The image must be 256x256 pixels."
        )
    return data


def save_png(png: bytes) -> str:
    """Store the file under a new random name and return the name."""
    folder = get_settings().storage_dir
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.png"
    (folder / name).write_bytes(png)
    return name


def delete_png(name: str) -> None:
    """Delete the file. If Windows is still using it, continue: nobody can open it any more."""
    try:
        (get_settings().storage_dir / name).unlink(missing_ok=True)
    except OSError as error:
        logger.warning("An image file could not be deleted: %s", type(error).__name__)
