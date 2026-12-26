"""Request and response shapes for messages."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field


def _check_case_number(value: str | None) -> str | None:
    value = " ".join((value or "").split())
    if len(value) > 20 or not all(char.isalnum() or char in " -/." for char in value):
        raise ValueError("Use at most 20 characters: letters, numbers, spaces and - / . only.")
    return value or None


CaseNumber = Annotated[
    str | None,
    AfterValidator(_check_case_number),
    Field(
        description="Optional, for example 24-0817. Stored as readable text: "
        "do not write client names or private details here."
    ),
]


class InboxItem(BaseModel):
    id: int
    sender_name: str
    sender_email: str
    sent_at: datetime
    opened_at: datetime | None
    image_url: str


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
