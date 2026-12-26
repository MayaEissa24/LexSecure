"""Connects the backend to the real encryption (AES-256-GCM) in security/.

Keys and messages exist only in memory here. Never save or log them.
"""

from integration.pipeline import (
    OpenResult,
    create_key,
    message_limit_bytes,
    open_secure_message,
)

__all__ = ["OpenResult", "create_key", "message_is_too_long", "open_secure_message"]


def message_is_too_long(message: str) -> bool:
    return len(message.encode("utf-8")) > message_limit_bytes()
