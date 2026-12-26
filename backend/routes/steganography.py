"""Hide a message in an image, and read it again."""

import hashlib
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from pydantic import EmailStr
from sqlalchemy import func, select

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import CurrentUser, DbSession
from schemas.messages import EmbedResponse, ExtractRequest, ExtractResponse
from services import (
    encryption_service,
    error_correction_service,
    gan_service,
    image_service,
)

router = APIRouter(prefix="/api/steganography", tags=["steganography"])


def _reads_back(stego_png: bytes, expected: bytes) -> bool:
    try:
        return error_correction_service.decode(gan_service.extract(stego_png)) == expected
    except error_correction_service.CorrectionError:
        return False


@router.post("/embed", status_code=status.HTTP_201_CREATED)
def embed(
    user: CurrentUser,
    db: DbSession,
    receiver_email: Annotated[EmailStr, Form()],
    message: Annotated[str, Form(min_length=1, max_length=20_000)],
    key: Annotated[str, Form(min_length=8, max_length=128)],
    image: Annotated[UploadFile, File()],
) -> EmbedResponse:
    """Encrypt the approved message, hide it in the image, check it, and send it."""
    if not message.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The message is empty.")
    receiver = db.scalar(select(User).where(User.email == receiver_email.lower()))
    if receiver is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No user has this email.")
    cover = image_service.read_upload(image, ("PNG", "JPEG"))

    encrypted = encryption_service.encrypt(message, key)
    try:
        frame = error_correction_service.encode(encrypted, gan_service.capacity_bytes())
    except error_correction_service.DataTooLongError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The message is too long for one image. Please make it shorter.",
        ) from None
    stego = gan_service.embed(cover, frame)
    if not _reads_back(stego, encrypted):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "This image cannot carry the message safely. Please choose another image.",
        )

    communication = Communication(
        sender_id=user.id, receiver_id=receiver.id, sent_at=func.now()
    )
    db.add(communication)
    db.flush()
    width, height = image_service.IMAGE_SIZE
    name = image_service.save_png(stego)
    try:
        db.add(
            ImageRecord(
                owner_id=user.id,
                communication_id=communication.id,
                storage_name=name,
                sha256=hashlib.sha256(stego).hexdigest(),
                width=width,
                height=height,
                size_bytes=len(stego),
            )
        )
        db.commit()
    except Exception:
        image_service.delete_png(name)
        raise
    return EmbedResponse(
        message_id=communication.id,
        receiver_email=receiver.email,
        is_mock=encryption_service.IS_MOCK,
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

    try:
        encrypted = error_correction_service.decode(gan_service.extract(path.read_bytes()))
        message = encryption_service.decrypt(encrypted, data.key)
    except encryption_service.WrongKeyError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The key is wrong.") from None
    except ValueError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The image is damaged and the message cannot be read.",
        ) from None

    if row.Communication.opened_at is None:
        row.Communication.opened_at = func.now()
        db.commit()
    response.headers["Cache-Control"] = "no-store"
    return ExtractResponse(
        message_id=data.message_id, message=message, is_mock=encryption_service.IS_MOCK
    )
