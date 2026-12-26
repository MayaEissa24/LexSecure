"""Request and response shapes for messages."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field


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


MAX_ID = 2**31 - 1  # largest id the database column can hold


class InboxItem(BaseModel):
    id: int
    sender_name: str
    sender_email: str
    case_number: str | None
    sent_at: datetime
    opened_at: datetime | None
    status: Literal["New", "Opened"]
    image_url: str


# repr=False keeps messages and keys out of any printed or logged object.
class PrepareRequest(BaseModel):
    receiver_email: EmailStr
    message: str = Field(min_length=1, max_length=20_000, repr=False)
    case_number: CaseNumber = None
    replace_message_id: int | None = Field(
        default=None,
        ge=1,
        le=MAX_ID,
        description="Regenerate: the prepared message to delete and replace with this one.",
    )


class PrepareResponse(BaseModel):
    message_id: int
    receiver_email: str
    case_number: str | None
    image_url: str
    original_url: str
    key: str = Field(repr=False, description="Shown only once. It is not saved.")
    key_fingerprint: str


class SendResponse(BaseModel):
    message_id: int
    sent_at: datetime


class ExtractRequest(BaseModel):
    message_id: int = Field(ge=1, le=MAX_ID)
    key: str = Field(min_length=1, max_length=128, repr=False)


class ExtractResponse(BaseModel):
    message_id: int
    message: str = Field(repr=False)
