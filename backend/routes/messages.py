"""Inbox, sending, and image download routes."""

from pathlib import Path as FilePath
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, func, or_, select

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import CurrentUser, DbSession
from schemas.messages import MAX_ID, InboxItem, SendResponse
from services import activity_service, gan_service

IMAGE_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

MessageId = Annotated[int, Path(ge=1, le=MAX_ID)]

router = APIRouter(prefix="/api/messages", tags=["messages"])


def stored_file(image: ImageRecord) -> FilePath:
    path = get_settings().storage_dir / image.storage_name
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    return path


def get_own_message(
    db: DbSession, user: User, message_id: int, *, not_sent: bool = False
) -> tuple[Communication, ImageRecord]:
    """Return a message made by this user. Everyone else gets 404.

    not_sent=True also refuses a message that was already sent, and holds the
    row so that it cannot be sent or replaced by another request meanwhile.
    """
    query = (
        select(Communication, ImageRecord)
        .join(ImageRecord, ImageRecord.communication_id == Communication.id)
        .where(Communication.id == message_id, Communication.sender_id == user.id)
    )
    if not_sent:
        query = query.with_for_update(of=Communication)
    row = db.execute(query).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    if not_sent and row.Communication.sent_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This message was already sent.")
    return row.Communication, row.ImageRecord


@router.get("/inbox")
def inbox(user: CurrentUser, db: DbSession) -> list[InboxItem]:
    """List the messages sent to the logged-in user, newest first."""
    rows = db.execute(
        select(Communication, User)
        .join(User, User.id == Communication.sender_id)
        .join(ImageRecord, ImageRecord.communication_id == Communication.id)
        .where(Communication.receiver_id == user.id, Communication.sent_at.is_not(None))
        .order_by(Communication.sent_at.desc(), Communication.id.desc())
    )
    return [
        InboxItem(
            id=message.id,
            sender_name=sender.full_name,
            sender_email=sender.email,
            case_number=message.case_number,
            sent_at=message.sent_at,
            opened_at=message.opened_at,
            status="Opened" if message.opened_at else "New",
            image_url=f"/api/messages/{message.id}/image",
        )
        for message, sender in rows
    ]


@router.post("/{message_id}/send")
def send(message_id: MessageId, user: CurrentUser, db: DbSession) -> SendResponse:
    """Deliver a prepared message. Only its sender can, and only once."""
    message, image = get_own_message(db, user, message_id, not_sent=True)
    stored_file(image)
    message.sent_at = func.now()
    activity_service.record(db, "send", user.id, message.id)
    db.commit()
    return SendResponse(message_id=message.id, sent_at=message.sent_at)


@router.get("/{message_id}/image", response_class=FileResponse)
def download_image(message_id: MessageId, user: CurrentUser, db: DbSession) -> FileResponse:
    """Download the image: the sender always can, the receiver only after it is sent."""
    image = db.scalar(
        select(ImageRecord)
        .join(Communication, Communication.id == ImageRecord.communication_id)
        .where(
            Communication.id == message_id,
            or_(
                Communication.sender_id == user.id,
                and_(Communication.receiver_id == user.id, Communication.sent_at.is_not(None)),
            ),
        )
    )
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    return FileResponse(
        stored_file(image),
        media_type="image/png",
        filename=f"message-{message_id}.png",
        headers=IMAGE_HEADERS,
    )


@router.get("/{message_id}/original", response_class=Response)
def original_photo(message_id: MessageId, user: CurrentUser, db: DbSession) -> Response:
    """Show the photo before the message was hidden. Only the sender can see it."""
    _, image = get_own_message(db, user, message_id)
    try:
        png = gan_service.original_photo(image.cover_name or "")
    except OSError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "The original photo is not available."
        ) from None
    return Response(png, media_type="image/png", headers=IMAGE_HEADERS)
