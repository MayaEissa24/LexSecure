"""Database tables.

Plaintext messages and decryption keys are never stored here.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(CreatedAt, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))


class Communication(CreatedAt, Base):
    """One message sent from a sender to a receiver."""

    __tablename__ = "communications"

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Optional and stored as readable text: no client names or private details.
    case_number: Mapped[str | None] = mapped_column(String(20))
    # Empty until the sender approves and sends the prepared image.
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Empty means New. Set when the receiver first opens it with the right key.
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImageRecord(CreatedAt, Base):
    """Details of a stored PNG. The image file itself is kept on disk."""

    __tablename__ = "image_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Empty when an image was uploaded only for detection.
    communication_id: Mapped[int | None] = mapped_column(
        ForeignKey("communications.id"), unique=True
    )
    storage_name: Mapped[str] = mapped_column(String(100), unique=True)
    # File name of the approved photo in assets/covers that was used.
    cover_name: Mapped[str | None] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int]
    height: Mapped[int]
    size_bytes: Mapped[int]


class Prediction(CreatedAt, Base):
    """A detector result for one image."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    image_id: Mapped[int] = mapped_column(ForeignKey("image_records.id"), index=True)
    label: Mapped[str] = mapped_column(String(10))
    probability: Mapped[float]
    is_mock: Mapped[bool]


class Explanation(CreatedAt, Base):
    """A SHAP explanation for one prediction."""

    __tablename__ = "explanations"

    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    explanation: Mapped[str] = mapped_column(Text)
    heatmap_name: Mapped[str | None] = mapped_column(String(100))
    is_mock: Mapped[bool]


class ActivityLog(CreatedAt, Base):
    """What happened and when. There is no free-text column on purpose."""

    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    communication_id: Mapped[int | None] = mapped_column(ForeignKey("communications.id"))
    action: Mapped[str] = mapped_column(String(50))
