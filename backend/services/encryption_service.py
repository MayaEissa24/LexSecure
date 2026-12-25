"""MOCK: the real encryption module is not delivered yet.

WARNING: THIS IS NOT ENCRYPTION. The message stays readable inside the
output. Use invented test messages only, never real client information.
"""

import hashlib
import hmac
import os

IS_MOCK = True
MARKER = b"DEMO-NOT-ENCRYPTED:"
SALT_SIZE = 16
CHECK_SIZE = 32


class WrongKeyError(ValueError):
    """The key does not match the message."""


def _key_check(key: str, salt: bytes) -> bytes:
    return hashlib.scrypt(key.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=CHECK_SIZE)


def encrypt(message: str, key: str) -> bytes:
    """Pack the message with a key check. The message is NOT hidden."""
    salt = os.urandom(SALT_SIZE)
    return MARKER + salt + _key_check(key, salt) + message.encode("utf-8")


def decrypt(data: bytes, key: str) -> str:
    """Return the message, or raise WrongKeyError if the key is wrong."""
    header_size = len(MARKER) + SALT_SIZE + CHECK_SIZE
    if not data.startswith(MARKER) or len(data) < header_size:
        raise ValueError("This is not a demo message.")
    salt = data[len(MARKER) : len(MARKER) + SALT_SIZE]
    check = data[len(MARKER) + SALT_SIZE : header_size]
    if not hmac.compare_digest(check, _key_check(key, salt)):
        raise WrongKeyError("The key is wrong.")
    return data[header_size:].decode("utf-8")
