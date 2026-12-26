"""Hide a message in an image, and read it again."""

import hashlib

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import CurrentUser, DbSession
from schemas.messages import EmbedRequest, EmbedResponse, ExtractRequest, ExtractResponse
from services import encryption_service, gan_service, image_service

router = APIRouter(prefix="/api/steganography", tags=["steganography"])

PHOTO_LOCK = 5_323_901  # any fixed number: names the lock in PostgreSQL


def _used_photos(db: DbSession) -> set[str]:
    """Photos that must not be used again. Empty when photos can be reused."""
    if not get_settings().covers_single_use:
        return set()
    # Wait for other senders, so two people never get the same photo.
    # PostgreSQL releases the lock when this request saves or fails.
    db.execute(select(func.pg_advisory_xact_lock(PHOTO_LOCK)))
    names = select(ImageRecord.cover_name).where(ImageRecord.cover_name.is_not(None))
    return set(db.scalars(names))


def _hide(message: str, key: str, used_photos: set[str]) -> gan_service.HiddenMessage:
    try:
        return gan_service.hide_message(message, key, used_photos)
    except gan_service.AllPhotosUsedError:
        problem = "All cover photos have been used. Please contact the administrator."
    except gan_service.NoCoverAvailableError:
        problem = "No cover photos are available. Please contact the administrator."
    except gan_service.EmbeddingFailedError:
        problem = "The message could not be hidden safely. Please try again."
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, problem)


@router.post("/embed", status_code=status.HTTP_201_CREATED)
def embed(
    data: EmbedRequest, user: CurrentUser, db: DbSession, response: Response
) -> EmbedResponse:
    """Encrypt the message, hide it in an approved photo, check it, and send it.

    The key is in this answer only. It is not saved and cannot be shown again.
    """
    if not data.message.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The message is empty.")
    if encryption_service.message_is_too_long(data.message):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The message is too long for one image. Please make it shorter.",
        )
    receiver = db.scalar(select(User).where(User.email == data.receiver_email.lower()))
    if receiver is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No user has this email.")

    key, fingerprint = encryption_service.create_key()
    hidden = _hide(data.message, key, _used_photos(db))

    communication = Communication(
        sender_id=user.id, receiver_id=receiver.id, sent_at=func.now()
    )
    db.add(communication)
    db.flush()
    width, height = image_service.IMAGE_SIZE
    name = image_service.save_png(hidden.png)
    try:
        db.add(
            ImageRecord(
                owner_id=user.id,
                communication_id=communication.id,
                storage_name=name,
                cover_name=hidden.cover_name,
                sha256=hashlib.sha256(hidden.png).hexdigest(),
                width=width,
                height=height,
                size_bytes=len(hidden.png),
            )
        )
        db.commit()
    except Exception:
        image_service.delete_png(name)
        raise
    response.headers["Cache-Control"] = "no-store"
    return EmbedResponse(
        message_id=communication.id,
        receiver_email=receiver.email,
        key=key,
        key_fingerprint=fingerprint,
    )


@router.post("/extract")
def extract(
    data: ExtractRequest, user: CurrentUser, db: DbSession, response: Response
) -> ExtractResponse:
    """Read a received message. Only the receiver can; everyone else gets 404."""
    row = db.execute(
        select(Communication, ImageRecord.storage_name)
        .join(ImageRecord, ImageRecord.communication_id == Communication.id)
        .where(Communication.id == data.message_id, Communication.receiver_id == user.id)
    ).one_or_none()
    path = get_settings().storage_dir / row.storage_name if row else None
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")

    result = encryption_service.open_secure_message(path.read_bytes(), data.key)
    if not result.ok:
        damaged = result.error_code == "invalid_image"
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT if damaged else status.HTTP_400_BAD_REQUEST,
            result.error_message,
        )

    if row.Communication.opened_at is None:
        row.Communication.opened_at = func.now()
        db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ExtractResponse(message_id=data.message_id, message=result.message)
