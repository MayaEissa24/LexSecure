"""Request and response shapes for messages."""

from datetime import datetime

from pydantic import BaseModel


class InboxItem(BaseModel):
    id: int
    sender_name: str
    sender_email: str
    sent_at: datetime
    opened_at: datetime | None
    image_url: str
