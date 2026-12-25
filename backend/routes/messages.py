"""Summary, inbox and image download routes."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from database.connection import get_settings
from database.models import Communication, ImageRecord, User
from routes.auth import CurrentUser, DbSession
from schemas.messages import InboxItem, SummarizeRequest, SummarizeResponse
from services import llm_service

MAX_ID = 2**31 - 1  # largest id the database column can hold

router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.post("/summarize")
def summarize(data: SummarizeRequest, user: CurrentUser) -> SummarizeResponse:
    """Return a draft summary. Nothing is saved: the sender must approve it first."""
    return SummarizeResponse(**llm_service.summarize(data.text))


@router.get("/inbox")
def inbox(user: CurrentUser, db: DbSession) -> list[InboxItem]:
    """List the messages sent to the logged-in user, newest first."""
    rows = db.execute(
        select(Communication, User)
        .join(User, User.id == Communication.sender_id)
        .join(ImageRecord, ImageRecord.communication_id == Communication.id)
        .where(Communication.receiver_id == user.id)
        .order_by(Communication.created_at.desc(), Communication.id.desc())
    )
    return [
        InboxItem(
            id=message.id,
            sender_name=sender.full_name,
            sender_email=sender.email,
            sent_at=message.created_at,
            opened_at=message.opened_at,
            image_url=f"/api/messages/{message.id}/image",
        )
        for message, sender in rows
    ]


@router.get("/{message_id}/image", response_class=FileResponse)
def download_image(
    message_id: Annotated[int, Path(ge=1, le=MAX_ID)], user: CurrentUser, db: DbSession
) -> FileResponse:
    """Download the image. Only the receiver can; everyone else gets 404."""
    storage_name = db.scalar(
        select(ImageRecord.storage_name)
        .join(Communication, Communication.id == ImageRecord.communication_id)
        .where(Communication.id == message_id, Communication.receiver_id == user.id)
    )
    path = get_settings().storage_dir / storage_name if storage_name else None
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found.")
    return FileResponse(
        path,
        media_type="image/png",
        filename=f"message-{message_id}.png",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
