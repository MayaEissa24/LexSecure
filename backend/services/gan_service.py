"""Hides messages in approved photos, using the team's GAN and error correction."""

import io
import json
import secrets
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from ai_models.gan import inference
from integration import pipeline
from integration.gan_adapter import (
    EmbeddingFailedError,
    NoCoverAvailableError,
    load_approved_covers,
)
from services import PROJECT_ROOT

COVER_DIR = PROJECT_ROOT / "assets" / "covers"
MAX_TRIES = 5


class AllPhotosUsedError(Exception):
    """Every approved photo was already used."""


@dataclass(frozen=True)
class HiddenMessage:
    png: bytes
    cover_name: str


def _hide_in(photo: Path, message: str, key: str) -> bytes | None:
    """Return the checked PNG, or None if this photo cannot carry the message."""
    # The pipeline picks a photo itself and does not say which one. Giving it a
    # list with one photo lets us choose the photo and remember its name.
    with TemporaryDirectory(prefix="lexsecure-") as folder:
        photo_list = Path(folder) / "approved.json"
        photo_list.write_text(json.dumps({"approved": [str(photo.resolve())]}))
        try:
            png = pipeline.send_secure_message(message, key, cover_dir=folder)
        except (EmbeddingFailedError, NoCoverAvailableError):
            return None
        except (OSError, SyntaxError, Image.DecompressionBombError):
            return None  # the photo file is missing or damaged
    opened = pipeline.open_secure_message(png, key)
    return png if opened.ok and opened.message == message else None


def hide_message(
    message: str, key: str, used_photos: Collection[str] = (), avoid: str | None = None
) -> HiddenMessage:
    """Encrypt and hide the message in a random approved photo.

    Tries up to MAX_TRIES different photos. The photo named avoid is used only
    when there is no other. Raises NoCoverAvailableError,
    AllPhotosUsedError or EmbeddingFailedError.
    """
    approved = load_approved_covers(COVER_DIR)
    photos = [photo for photo in approved if photo.name not in used_photos]
    if not photos:
        raise AllPhotosUsedError
    photos = [photo for photo in photos if photo.name != avoid] or photos
    for photo in secrets.SystemRandom().sample(photos, min(MAX_TRIES, len(photos))):
        png = _hide_in(photo, message, key)
        if png is not None:
            return HiddenMessage(png, photo.name)
    raise EmbeddingFailedError("No photo could carry the message.")


def original_photo(cover_name: str) -> bytes:
    """Return the photo before hiding, with the same 256x256 crop, as a PNG file."""
    output = io.BytesIO()
    with Image.open(COVER_DIR / cover_name) as photo:
        inference.prepare_cover(photo).save(output, format="PNG")
    return output.getvalue()
