"""Prepare an image with a hidden message, and read it again."""

import hashlib

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import delete, func, select

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import CurrentUser, DbSession
from routes.messages import get_own_message, stored_file
from schemas.messages import ExtractRequest, ExtractResponse, PrepareRequest, PrepareResponse
from services import activity_service, encryption_service, gan_service, image_service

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


def _hide(
    message: str, key: str, used_photos: set[str], avoid: str | None
) -> gan_service.HiddenMessage:
    try:
        return gan_service.hide_message(message, key, used_photos, avoid)
    except gan_service.AllPhotosUsedError:
        problem = "All cover photos have been used. Please contact the administrator."
    except gan_service.NoCoverAvailableError:
        problem = "No cover photos are available. Please contact the administrator."
    except gan_service.EmbeddingFailedError:
        problem = "The message could not be hidden safely. Please try again."
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, problem)


@router.post("/prepare", status_code=status.HTTP_201_CREATED)
def prepare(
    data: PrepareRequest, user: CurrentUser, db: DbSession, response: Response
) -> PrepareResponse:
    """Encrypt the message, hide it in an approved photo and check it. Nothing is sent yet.

    The key is in this answer only. It is not saved and cannot be shown again.
    To regenerate, prepare again with replace_message_id: the old image is
    deleted, but only after the new one is ready.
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
    old_message = old_image = old_file = old_photo = None
    if data.replace_message_id is not None:
        old_message, old_image = get_own_message(
            db, user, data.replace_message_id, not_sent=True
        )
        old_file, old_photo = old_image.storage_name, old_image.cover_name

    key, fingerprint = encryption_service.create_key()
    # The old photo was never sent, so it may be used again, but not for this image.
    hidden = _hide(data.message, key, _used_photos(db) - {old_photo}, avoid=old_photo)

    message = Communication(
        sender_id=user.id, receiver_id=receiver.id, case_number=data.case_number
    )
    db.add(message)
    db.flush()
    width, height = image_service.IMAGE_SIZE
    name = image_service.save_png(hidden.png)
    try:
        db.add(
            ImageRecord(
                owner_id=user.id,
                communication_id=message.id,
                storage_name=name,
                cover_name=hidden.cover_name,
                sha256=hashlib.sha256(hidden.png).hexdigest(),
                width=width,
                height=height,
                size_bytes=len(hidden.png),
            )
        )
        activity_service.record(db, "prepare", user.id, message.id)
        if old_message is not None:
            activity_service.forget_message(db, old_message.id)
            db.execute(delete(ImageRecord).where(ImageRecord.id == old_image.id))
            db.execute(delete(Communication).where(Communication.id == old_message.id))
        db.commit()
    except Exception:
        image_service.delete_png(name)
        raise
    if old_file is not None:
        image_service.delete_png(old_file)
    response.headers["Cache-Control"] = "no-store"
    return PrepareResponse(
        message_id=message.id,
        receiver_email=receiver.email,
        case_number=message.case_number,
        image_url=f"/api/messages/{message.id}/image",
        original_url=f"/api/messages/{message.id}/original",
        key=key,
        key_fingerprint=fingerprint,
    )


@router.post("/extract")
def extract(
    data: ExtractRequest, user: CurrentUser, db: DbSession, response: Response
) -> ExtractResponse:
    """Read a message after it is sent. Only the receiver can; everyone else gets 404."""
    row = db.execute(
        select(Communication, ImageRecord)
        .join(ImageRecord, ImageRecord.communication_id == Communication.id)
        .where(
            Communication.id == data.message_id,
            Communication.receiver_id == user.id,
            Communication.sent_at.is_not(None),
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    png = stored_file(row.ImageRecord).read_bytes()

    result = encryption_service.open_secure_message(png, data.key)
    if not result.ok:
        damaged = result.error_code == "invalid_image"
        if not damaged:
            activity_service.record(db, "wrong_key", user.id, data.message_id)
            db.commit()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT if damaged else status.HTTP_400_BAD_REQUEST,
            result.error_message,
        )

    if row.Communication.opened_at is None:
        row.Communication.opened_at = func.now()
    activity_service.record(db, "open", user.id, data.message_id)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ExtractResponse(message_id=data.message_id, message=result.message)
