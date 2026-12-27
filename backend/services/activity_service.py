"""Saves who did what and when. Never a message, key, password or email."""

from typing import Literal

from sqlalchemy import update
from sqlalchemy.orm import Session

from database.models import ActivityLog

# wrong_key: the message could not be opened. A changed image gives the same error.
Action = Literal["login", "prepare", "send", "open", "wrong_key"]


def record(db: Session, action: Action, user_id: int, message_id: int | None = None) -> None:
    """Add one entry. The caller commits it together with the action itself."""
    db.add(ActivityLog(user_id=user_id, communication_id=message_id, action=action))


def forget_message(db: Session, message_id: int) -> None:
    """Keep the entries of a message that will be deleted, but without its number."""
    db.execute(
        update(ActivityLog)
        .where(ActivityLog.communication_id == message_id)
        .values(communication_id=None)
    )
