"""Request and response shapes for messages."""

from datetime import datetime

from pydantic import BaseModel, Field


class InboxItem(BaseModel):
    id: int
    sender_name: str
    sender_email: str
    sent_at: datetime
    opened_at: datetime | None
    image_url: str


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class SummarizeResponse(BaseModel):
    summary: str
    is_mock: bool


class EmbedResponse(BaseModel):
    message_id: int
    receiver_email: str
    is_mock: bool


class ExtractRequest(BaseModel):
    message_id: int = Field(ge=1, le=2**31 - 1)
    key: str = Field(min_length=1, max_length=128)


class ExtractResponse(BaseModel):
    message_id: int
    message: str
    is_mock: bool
